# Frontend Dockerfile - Flutter web (multi-stage)
# Builder stage
FROM cirrusci/flutter:stable AS builder
WORKDIR /app

# Copy flutter app
COPY frontend/flutter_app/ /app

# Build web release
RUN flutter channel stable \
  && flutter upgrade --force \
  && flutter pub get \
  && flutter build web --release

# Runtime stage - nginx static
FROM nginx:alpine
COPY --from=builder /app/build/web /usr/share/nginx/html
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
