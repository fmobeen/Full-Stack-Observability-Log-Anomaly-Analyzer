package com.fmobeen.observability.ingestion;

import static org.assertj.core.api.Assertions.assertThat;

import com.fmobeen.observability.ingestion.alerts.AlertObservation;
import com.fmobeen.observability.ingestion.alerts.AlertPersistenceService;
import com.fmobeen.observability.ingestion.alerts.AlertRecord;
import com.fmobeen.observability.ingestion.alerts.AlertRecordRepository;
import com.fmobeen.observability.ingestion.events.LogEvent;
import com.fmobeen.observability.ingestion.metrics.IngestionMetrics;
import com.fmobeen.observability.ingestion.persistence.EventIngestionService;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Instant;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.bson.Document;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.ObjectMapper;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(IngestionApplicationTests.TestSecurityConfiguration.class)
class IngestionApplicationTests {

    @TestConfiguration
    static class TestSecurityConfiguration {
        @Bean
        @Primary
        JwtDecoder integrationTestJwtDecoder() {
            return token -> {
                Instant now = Instant.now();
                return Jwt.withTokenValue(token)
                        .header("alg", "none")
                        .subject("integration-test-user")
                        .issuer("http://localhost:8180/realms/log-analyzer")
                        .audience(List.of("log-analyzer-api"))
                        .issuedAt(now)
                        .expiresAt(now.plusSeconds(300))
                        .build();
            };
        }
    }

    @Container
    private static final KafkaContainer KAFKA =
            new KafkaContainer(DockerImageName.parse("apache/kafka:4.1.1"));

    @Container
    private static final MongoDBContainer MONGO =
            new MongoDBContainer(DockerImageName.parse("mongo:7"));

    @Container
    private static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer(DockerImageName.parse("postgres:17-alpine"));

    @DynamicPropertySource
    static void configureContainers(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers", KAFKA::getBootstrapServers);
        registry.add("spring.mongodb.uri", MONGO::getReplicaSetUrl);
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("app.kafka.retry-interval-ms", () -> 20);
        registry.add("app.kafka.retries", () -> 2);
    }

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private EventIngestionService ingestionService;

    @Autowired
    private MongoTemplate mongoTemplate;

    @Autowired
    private AlertRecordRepository alertRecordRepository;

    @Autowired
    private AlertPersistenceService alertPersistenceService;

    @Autowired
    private IngestionMetrics ingestionMetrics;

    @Autowired
    private KafkaTemplate<String, String> kafkaTemplate;

    @LocalServerPort
    private int port;

    @BeforeEach
    void clearLogs() {
        mongoTemplate.dropCollection("logs");
        alertRecordRepository.deleteAll();
    }

    @Test
    void healthEndpointReportsOk() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/health"))
                .GET()
                .build();
        HttpResponse<String> response = HttpClient.newHttpClient().send(
                request,
                HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.body()).contains("\"status\":\"ok\"");
    }

    @Test
    void internalEndpointsRequireAnAccessToken() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/internal/alerts"))
                .GET()
                .build();
        HttpResponse<String> response = HttpClient.newHttpClient().send(
                request,
                HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(401);
    }

    @Test
    void prometheusEndpointExposesPipelineMetricsWithoutAuthentication() throws Exception {
        ingestionMetrics.eventsIngested(3);
        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> health = client.send(
                HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/health"))
                        .GET()
                        .build(),
                HttpResponse.BodyHandlers.ofString());
        HttpResponse<String> metrics = client.send(
                HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/actuator/prometheus"))
                        .GET()
                        .build(),
                HttpResponse.BodyHandlers.ofString());

        assertThat(health.statusCode()).isEqualTo(200);
        assertThat(metrics.statusCode()).isEqualTo(200);
        assertThat(metrics.body())
                .contains("app_log_events_ingested_total")
                .contains("app_kafka_consumer_lag_records")
                .contains("http_server_requests_seconds_bucket");
    }

    @Test
    void logEventUsesTheExistingSnakeCaseWireFormat() throws Exception {
        LogEvent event = new LogEvent(
                UUID.fromString("6c9e92d2-f85f-4dbd-8e14-79f24c9fd6a6"),
                Instant.parse("2026-12-11T20:06:33Z"),
                "gateway-api",
                "/api/search",
                503,
                1460.0,
                "trace-123",
                "Upstream timeout");

        String json = objectMapper.writeValueAsString(event);

        assertThat(json)
                .contains("\"event_id\"")
                .contains("\"service_name\":\"gateway-api\"")
                .contains("\"status_code\":503")
                .contains("\"latency_ms\":1460.0")
                .contains("\"trace_id\":\"trace-123\"");
        assertThat(objectMapper.readValue(json, LogEvent.class)).isEqualTo(event);
    }

    @Test
    void kafkaConsumerPersistsAndDeduplicatesEventsByEventId() {
        LogEvent event = new LogEvent(
                UUID.randomUUID(),
                Instant.parse("2026-12-11T20:06:33Z"),
                "gateway-api",
                "/api/search",
                503,
                1460.0,
                "trace-123",
                "Upstream timeout");

        assertThat(ingestionService.publishAndAwait(List.of(event))).isEqualTo(1);
        assertThat(ingestionService.publishAndAwait(List.of(event))).isEqualTo(1);

        Document stored = mongoTemplate.findById(event.eventId().toString(), Document.class, "logs");
        assertThat(mongoTemplate.getCollection("logs").countDocuments()).isEqualTo(1);
        assertThat(stored.getString("event_id")).isEqualTo(event.eventId().toString());
        assertThat(stored.getString("service_name")).isEqualTo("gateway-api");
        assertThat(stored.getInteger("status_code")).isEqualTo(503);
    }

    @Test
    void malformedEventsAreRetriedAndSentToTheDeadLetterTopic() throws Exception {
        String key = "poison-" + UUID.randomUUID();
        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, KAFKA.getBootstrapServers());
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, "dlt-test-" + UUID.randomUUID());
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);

        try (KafkaConsumer<String, String> dltConsumer = new KafkaConsumer<>(properties)) {
            dltConsumer.subscribe(List.of("log-events.DLT"));
            kafkaTemplate.send("log-events", key, "{invalid-json").get();

            String deadLetter = null;
            long deadline = System.nanoTime() + Duration.ofSeconds(20).toNanos();
            while (deadLetter == null && System.nanoTime() < deadline) {
                ConsumerRecords<String, String> records = dltConsumer.poll(Duration.ofMillis(200));
                for (var record : records.records("log-events.DLT")) {
                    if (key.equals(record.key())) {
                        deadLetter = record.value();
                        break;
                    }
                }
            }

            assertThat(deadLetter).isEqualTo("{invalid-json");
        }
    }

    @Test
    void alertFindingsAreUpsertedAsHistoricalRecords() throws Exception {
        Instant timestamp = Instant.parse("2026-12-11T20:06:00Z");
        AlertObservation first = new AlertObservation(
                timestamp,
                "gateway-api",
                "latency_ms",
                1460.0,
                3.2,
                "WARNING",
                "latency spike detected for gateway-api",
                List.of("trace-123"));

        HttpResponse<String> firstResponse = postAlerts(List.of(first));

        assertThat(firstResponse.statusCode()).isEqualTo(200);
        assertThat(firstResponse.body()).contains("\"persisted\":1");
        AlertRecord firstRecord = alertRecordRepository.findAll().get(0);

        AlertObservation updated = new AlertObservation(
                timestamp,
                "gateway-api",
                "latency_ms",
                1800.0,
                4.2,
                "CRITICAL",
                "latency spike detected for gateway-api",
                List.of("trace-456"));
        HttpResponse<String> updateResponse = postAlerts(List.of(updated));

        assertThat(updateResponse.statusCode()).isEqualTo(200);
        assertThat(alertRecordRepository.count()).isEqualTo(1);
        AlertRecord persisted = alertRecordRepository.findAll().get(0);
        assertThat(persisted.getId()).isEqualTo(firstRecord.getId());
        assertThat(persisted.getValue()).isEqualTo(1800.0);
        assertThat(persisted.getSeverity()).isEqualTo("CRITICAL");
        assertThat(persisted.getTraceIds()).containsExactly("trace-456");
        assertThat(persisted.getFirstSeenAt()).isEqualTo(firstRecord.getFirstSeenAt());
        assertThat(persisted.getLastSeenAt()).isAfterOrEqualTo(firstRecord.getLastSeenAt());
    }

    @Test
    void concurrentAlertFindingsUpsertWithoutDuplicateRows() throws Exception {
        AlertObservation observation = new AlertObservation(
                Instant.parse("2026-12-11T20:06:00Z"),
                "gateway-api",
                "latency_ms",
                1460.0,
                3.2,
                "WARNING",
                "latency spike detected for gateway-api",
                List.of("trace-123"));
        int callers = 8;
        CountDownLatch ready = new CountDownLatch(callers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(callers);
        List<Future<Integer>> results = new ArrayList<>();
        try {
            for (int i = 0; i < callers; i++) {
                results.add(executor.submit(() -> {
                    ready.countDown();
                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Concurrent persistence test did not start");
                    }
                    return alertPersistenceService.persist(List.of(observation));
                }));
            }
            assertThat(ready.await(10, TimeUnit.SECONDS)).isTrue();
            start.countDown();
            for (Future<Integer> result : results) {
                assertThat(result.get(20, TimeUnit.SECONDS)).isEqualTo(1);
            }
        } finally {
            start.countDown();
            executor.shutdownNow();
        }

        assertThat(alertRecordRepository.count()).isEqualTo(1);
    }

    private HttpResponse<String> postAlerts(List<AlertObservation> observations) throws Exception {
        String payload = objectMapper.writeValueAsString(observations);
        HttpRequest request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/internal/alerts"))
                .header("Content-Type", "application/json")
                .header("Authorization", "Bearer integration-test-token")
                .POST(HttpRequest.BodyPublishers.ofString(payload))
                .build();
        return HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString());
    }
}
