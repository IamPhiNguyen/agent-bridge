# AgentBridge Production Deployment Guide

## Security Checklist

### 1. Authentication
```bash
# Generate strong secret
export SHARED_SECRET=$(openssl rand -base64 32)

# Set in .env
AUTH_ENABLED=true
SHARED_SECRET=$SHARED_SECRET
```

### 2. Network Security
- Use HTTPS with proper certificates
- Configure firewall rules
- Use VPN for cross-region communication
- Implement rate limiting

### 3. Database
For production, consider PostgreSQL:
```bash
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/agentbridge
```

## Docker Production Setup

### docker-compose.prod.yml
```yaml
version: '3.8'

services:
  agentbridge:
    image: agentbridge:latest
    container_name: agentbridge_prod
    ports:
      - "127.0.0.1:8787:8787"  # Only expose to localhost
    volumes:
      - agentbridge_data:/data
    environment:
      - DATABASE_URL=postgresql+asyncpg://postgres:password@db/agentbridge
      - AUTH_ENABLED=true
      - SHARED_SECRET=${SHARED_SECRET}
      - DEBUG=false
    depends_on:
      - db
    restart: always
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8787/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
        reservations:
          cpus: '0.5'
          memory: 512M

  db:
    image: postgres:15-alpine
    container_name: agentbridge_db
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=password
      - POSTGRES_DB=agentbridge
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: always

  nginx:
    image: nginx:alpine
    container_name: agentbridge_nginx
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      - agentbridge
    restart: always

volumes:
  agentbridge_data:
  postgres_data:
```

### Nginx Configuration
```nginx
upstream agentbridge {
    server agentbridge:8787;
}

server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/nginx/certs/cert.pem;
    ssl_certificate_key /etc/nginx/certs/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    location / {
        proxy_pass http://agentbridge;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws/ {
        proxy_pass http://agentbridge;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400;
    }
}
```

## Kubernetes Deployment

### agentbridge-deployment.yaml
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: agentbridge
  labels:
    app: agentbridge
spec:
  replicas: 3
  selector:
    matchLabels:
      app: agentbridge
  template:
    metadata:
      labels:
        app: agentbridge
    spec:
      containers:
      - name: agentbridge
        image: your-registry/agentbridge:latest
        ports:
        - containerPort: 8787
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: agentbridge-secrets
              key: database-url
        - name: SHARED_SECRET
          valueFrom:
            secretKeyRef:
              name: agentbridge-secrets
              key: shared-secret
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8787
          initialDelaySeconds: 30
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8787
          initialDelaySeconds: 5
          periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: agentbridge
spec:
  selector:
    app: agentbridge
  ports:
  - port: 80
    targetPort: 8787
  type: LoadBalancer
```

## Monitoring

### Prometheus Metrics
Add to your configuration:
```python
# In api/app.py
from prometheus_client import Counter, Histogram, generate_latest

# Metrics
agent_registrations = Counter('agentbridge_registrations_total', 'Total agent registrations')
message_sent = Counter('agentbridge_messages_sent_total', 'Total messages sent')
task_completed = Counter('agentbridge_tasks_completed_total', 'Total tasks completed')
request_duration = Histogram('agentbridge_request_duration_seconds', 'Request duration')

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

### Logging
Configure structured logging:
```python
import structlog

logger = structlog.get_logger()

# Log important events
logger.info("agent_registered", agent_id=agent.id, name=agent.name)
logger.error("task_failed", task_id=task.id, error=str(e))
```

## Backup Strategy

### Database Backup
```bash
#!/bin/bash
# backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backups"

# PostgreSQL backup
pg_dump $DATABASE_URL > $BACKUP_DIR/agentbridge_$DATE.sql

# Compress
gzip $BACKUP_DIR/agentbridge_$DATE.sql

# Upload to S3
aws s3 cp $BACKUP_DIR/agentbridge_$DATE.sql.gz s3://your-bucket/backups/

# Clean old backups
find $BACKUP_DIR -name "*.sql.gz" -mtime +7 -delete
```

### Disaster Recovery
1. Regular automated backups (hourly/daily)
2. Cross-region backup replication
3. Test restore procedures monthly
4. Document recovery procedures

## Performance Tuning

### Database Optimization
```sql
-- Add indexes for common queries
CREATE INDEX idx_messages_timestamp ON messages(timestamp DESC);
CREATE INDEX idx_agents_status_lastseen ON agents(status, last_seen);
CREATE INDEX idx_tasks_status_priority ON tasks(status, priority DESC);
```

### Connection Pooling
```python
# In config.py
DATABASE_POOL_SIZE = 20
DATABASE_MAX_OVERFLOW = 10
DATABASE_POOL_TIMEOUT = 30
```

### Caching
Consider Redis for:
- Agent discovery cache
- Message queue overflow
- Session storage

## Scaling Strategies

### Horizontal Scaling
1. Use load balancer for multiple instances
2. Implement sticky sessions for WebSockets
3. Use Redis for shared state

### Vertical Scaling
- Monitor CPU/memory usage
- Scale based on concurrent connections
- Use autoscaling groups

## Maintenance

### Health Checks
```bash
# health_check.sh
#!/bin/bash
response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8787/health)
if [ $response != "200" ]; then
    echo "Health check failed"
    # Send alert
    exit 1
fi
```

### Log Rotation
```
# /etc/logrotate.d/agentbridge
/var/log/agentbridge/*.log {
    daily
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 agentbridge agentbridge
    sharedscripts
    postrotate
        systemctl reload agentbridge
    endscript
}
```

## Security Updates

1. Regular dependency updates:
```bash
pip install --upgrade pip-audit
pip-audit
```

2. Container scanning:
```bash
docker scan agentbridge:latest
```

3. Security monitoring:
- Set up alerts for failed auth attempts
- Monitor for unusual traffic patterns
- Regular security audits

## Support

For production support:
- Monitor error rates
- Set up alerting
- Document runbooks
- Train operations team