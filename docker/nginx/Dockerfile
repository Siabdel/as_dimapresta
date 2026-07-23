# Étape 1 : build de la SPA Vue. WORKDIR reproduit la position réelle du dossier
# dans le dépôt (copro/frontend/) pour que vite.config.js (outDir: ../static/copro/dist,
# convention du dépôt — voir CLAUDE.md) résolve exactement comme en local, sans y toucher.
FROM node:20-alpine AS frontend-builder
WORKDIR /build/copro/frontend
COPY copro/frontend/package.json copro/frontend/package-lock.json ./
RUN npm ci
COPY copro/frontend/ .
RUN npm run build

# Étape 2 : nginx sert le build (SPA + assets) en statique, et fait reverse-proxy
# vers le backend Django pour /api/ et /admin/.
FROM nginx:1.27-alpine
COPY --from=frontend-builder /build/copro/static/copro/dist /usr/share/nginx/html
COPY docker/nginx/nginx.conf /etc/nginx/conf.d/default.conf
