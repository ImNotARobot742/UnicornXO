# Frontend Dockerfile - Flutter web (multi-stage)
# Builder stage
FROM cirrusci/flutter:latest AS builder
WORKDIR /app

# Copy flutter app
COPY frontend/flutter_app/ /app

# Build web release
RUN set -eux; \
  # install latest stable Flutter into /opt/flutter and use it for the build
  git clone https://github.com/flutter/flutter.git -b stable --depth 1 /opt/flutter; \
  /opt/flutter/bin/flutter --version; \
  /opt/flutter/bin/flutter pub get; \
  /opt/flutter/bin/flutter build web --release

# Runtime stage - nginx static
FROM nginx:alpine
COPY --from=builder /app/build/web /usr/share/nginx/html
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
