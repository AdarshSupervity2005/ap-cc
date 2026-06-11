# Stage 1: Install dependencies
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json* ./
COPY copy-pdf-worker.js ./
RUN npm install
 
# Run the PDF worker copy script after dependencies are installed
RUN node copy-pdf-worker.js
 
# Stage 2: Build the application
FROM node:20-alpine AS builder
WORKDIR /app
 
# Accept build arguments that will be used as environment variables
# Default values set for production deployment with /apcmd subpath
ARG UI_PATH=/apcmd
ARG NEXT_PUBLIC_API_BASE_URL=https://supervity-agents.dpsg.net/apcmd/api
ARG NEXT_PUBLIC_API_TIMEOUT=30000
ARG NEXT_PUBLIC_ENABLE_DEBUG=false
ARG KEYCLOAK_CLIENT_SECRET=4748jrcW1Szrfdp2QIbBIc4GkoXzdzdq
 
ARG KEYCLOAK_URL=https://supervity-ai.dpsg.net/auth
 
ARG KEYCLOAK_PORT=8080  
ARG KEYCLOAK_HOST=keycloak1
ARG KEYCLOAK_USE_SSO=true
 
ARG FRONTEND_ROOT_URL=https://supervity-agents.dpsg.net/apcmd
 
 
ARG NEXTAUTH_SECRET=ixvqZkA6LlAvCNSq+myUU8omEQnBUluzhXQmXfybHfA=
 
ARG KEYCLOAK_CLIENT_ID=supervity-frontend  
ARG NEXTAUTH_URL=http://supervity-agents.dpsg.net/apcmd/api/auth
 
 
ARG KEYCLOAK_ISSUER=http://supervity-ai.dpsg.net/auth/realms/supervity
ARG KEYCLOAK_REALM=supervity
 
 
ARG NEXT_PUBLIC_OIDC_CLIENT_ID=supervity-frontend
ARG NEXT_PUBLIC_OIDC_ISSUER=http://supervity-ai.dpsg.net/auth/realms/supervity
ARG NEXT_PUBLIC_OIDC_CLIENT_SECRET=4748jrcW1Szrfdp2QIbBIc4GkoXzdzdq
ARG NEXT_PUBLIC_API_BASE_URL=http://supervity-agents.dpsg.net/apcmd/api
ARG BACKEND_PATH=/apcmd/api
 
 
# Set environment variables for build time
ENV UI_PATH=$UI_PATH
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
ENV NEXT_PUBLIC_API_TIMEOUT=$NEXT_PUBLIC_API_TIMEOUT
ENV NEXT_PUBLIC_ENABLE_DEBUG=$NEXT_PUBLIC_ENABLE_DEBUG
ENV KEYCLOAK_CLIENT_SECRET=$KEYCLOAK_CLIENT_SECRET
ENV NEXTAUTH_SECRET=$NEXTAUTH_SECRET
ENV KEYCLOAK_CLIENT_ID=$KEYCLOAK_CLIENT_ID
ENV NEXTAUTH_URL=$NEXTAUTH_URL
ENV KEYCLOAK_ISSUER=$KEYCLOAK_ISSUER
ENV NEXT_PUBLIC_OIDC_CLIENT_ID=$NEXT_PUBLIC_OIDC_CLIENT_ID
ENV NEXT_PUBLIC_OIDC_ISSUER=$NEXT_PUBLIC_OIDC_ISSUER
ENV NEXT_PUBLIC_OIDC_CLIENT_SECRET=$NEXT_PUBLIC_OIDC_CLIENT_SECRET
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
ENV BACKEND_PATH=$BACKEND_PATH
ENV KEYCLOAK_HOST=$KEYCLOAK_HOST
ENV KEYCLOAK_PORT=$KEYCLOAK_PORT
ENV KEYCLOAK_REALM=$KEYCLOAK_REALM
ENV KEYCLOAK_URL=$KEYCLOAK_URL
ENV FRONTEND_ROOT_URL=$FRONTEND_ROOT_URL
ENV KEYCLOAK_USE_SSO=$KEYCLOAK_USE_SSO
 
COPY --from=deps /app/node_modules ./node_modules
COPY . .
 
# Copy the generated PDF worker files from the deps stage to ensure they're included
# This overwrites any existing files in the source public directory with the correct versions
COPY --from=deps /app/public/pdf.worker.mjs ./public/pdf.worker.mjs
 
# Build the application with environment variables embedded
RUN npm run build
 
# Stage 3: Production image
FROM node:20-alpine AS runner
WORKDIR /app
 
# Install curl for health checks
RUN apk add --no-cache curl
 
# Set production environment
ENV NODE_ENV=production
 
# Create a non-root user to run the application
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs
 
# Copy built app from builder (using standalone output)
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
 
# Switch to non-root user
USER nextjs
 
EXPOSE 3000
 
# Health check for the Next.js application
HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=40s \
  CMD curl -f http://localhost:3000/ || exit 1
 
# Use the standalone server directly
CMD ["node", "server.js"]
 
