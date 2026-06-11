# 🐳 Supervity AP Command Center - Docker Guide

## 📋 Prerequisites
- Docker installed and running
- Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)

---

## 🚀 How to Start

### ⚡ One-Line Start (Recommended)
```bash
# Build and start everything at once
./start.sh YOUR_GEMINI_API_KEY
```

### 📋 Manual Steps (if you prefer)

#### 1. Build the images
```bash
# Build backend
docker build -t supervity-backend .

# Build frontend  
docker build -t supervity-frontend ./supervity-ap-frontend
```

#### 2. Create network
```bash
docker network create supervity-network
```

#### 3. Start the application
```bash
# Start backend (replace YOUR_API_KEY with your actual Gemini API key)
docker run -d \
  --name supervity-backend \
  --network supervity-network \
  -p 8000:8000 \
  -v $(pwd)/generated_documents:/app/generated_documents \
  -e GEMINI_API_KEY="YOUR_API_KEY" \
  supervity-backend

# Start frontend
docker run -d \
  --name supervity-frontend \
  --network supervity-network \
  -p 3000:3000 \
  -e NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api \
  supervity-frontend
```

---

## 🌐 How to Use

Once started, open your browser:

- **Main Application**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/api/health

---

## 🛑 How to Stop

### ⚡ One-Line Stop (Recommended)
```bash
# Stop and remove everything
./stop.sh
```

### 📋 Manual Stop
```bash
# Stop containers
docker stop supervity-backend supervity-frontend

# Remove containers (optional - to clean up)
docker rm supervity-backend supervity-frontend
```

---

## 🔄 How to Rebuild

### If you changed backend code:
```bash
# Stop and remove
docker stop supervity-backend
docker rm supervity-backend

# Rebuild and restart
docker build -t supervity-backend .
docker run -d \
  --name supervity-backend \
  --network supervity-network \
  -p 8000:8000 \
  -v $(pwd)/generated_documents:/app/generated_documents \
  -e GEMINI_API_KEY="YOUR_API_KEY" \
  supervity-backend
```

### If you changed frontend code:
```bash
# Stop and remove
docker stop supervity-frontend
docker rm supervity-frontend

# Rebuild and restart
docker build -t supervity-frontend ./supervity-ap-frontend
docker run -d \
  --name supervity-frontend \
  --network supervity-network \
  -p 3000:3000 \
  -e NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api \
  supervity-frontend
```

---

## 🧹 How to Clear Cache/Clean Up

### Clear Docker cache:
```bash
# Remove all stopped containers
docker container prune -f

# Remove unused images
docker image prune -f

# Remove unused volumes
docker volume prune -f

# Nuclear option - remove everything unused
docker system prune -a -f
```

### Reset application data:
```bash
# Remove the database file (will recreate on next start)
rm -f ap_data.db

# Clear generated documents
rm -rf generated_documents/*
```

---

## 🔍 Useful Commands

```bash
# Check if containers are running
docker ps

# View logs
docker logs supervity-backend
docker logs supervity-frontend

# View logs in real-time
docker logs -f supervity-backend

# Restart containers
docker restart supervity-backend supervity-frontend

# Check container status
docker ps -a
```

---

## ⚠️ Troubleshooting

### If PDF processing fails:
- Make sure you set your actual `GEMINI_API_KEY`
- Check logs: `docker logs supervity-backend`

### If frontend can't connect to backend:
- Make sure both containers are on the same network
- Check that backend is healthy: `docker ps`

### If containers won't start:
- Check if ports are already in use: `lsof -i :3000` or `lsof -i :8000`
- Try removing old containers: `docker rm supervity-backend supervity-frontend` 