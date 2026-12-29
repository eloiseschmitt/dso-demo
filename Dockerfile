FROM eclipse-temurin:17-jre-alpine

WORKDIR /app

RUN addgroup -S -g 10001 appgroup && \
    adduser -S -D -H -u 10001 -G appgroup appuser

COPY target/demo-0.0.1-SNAPSHOT.jar /app/demo.jar

RUN chmod 0444 /app/demo.jar

USER 10001:10001

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/demo.jar"]