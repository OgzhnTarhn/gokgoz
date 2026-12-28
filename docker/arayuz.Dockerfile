# Operator ekrani: statik derleme, yetkisiz kullaniciyla nginx.
FROM node:22-alpine AS derle
WORKDIR /ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ui/ ./
RUN npm test && npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=derle /ui/out /usr/share/nginx/html
