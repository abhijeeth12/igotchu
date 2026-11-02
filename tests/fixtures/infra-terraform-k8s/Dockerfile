FROM node:latest
WORKDIR /app
ENV API_KEY=abc123
COPY . .
RUN npm ci
CMD ["node", "server.js"]
