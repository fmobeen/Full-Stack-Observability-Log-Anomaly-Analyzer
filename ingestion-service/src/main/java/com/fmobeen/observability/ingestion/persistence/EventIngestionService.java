package com.fmobeen.observability.ingestion.persistence;

import com.fmobeen.observability.ingestion.events.LogEvent;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.apache.kafka.common.KafkaException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;
import tools.jackson.databind.ObjectMapper;

@Service
public class EventIngestionService {

    private final KafkaTemplate<String, String> kafkaTemplate;
    private final MongoTemplate mongoTemplate;
    private final ObjectMapper objectMapper;
    private final String topic;
    private final long publishTimeoutMs;
    private final long processingTimeoutMs;
    private final long pollIntervalMs;

    public EventIngestionService(
            KafkaTemplate<String, String> kafkaTemplate,
            MongoTemplate mongoTemplate,
            ObjectMapper objectMapper,
            @Value("${app.kafka.topic}") String topic,
            @Value("${app.kafka.publish-timeout-ms}") long publishTimeoutMs,
            @Value("${app.kafka.processing-timeout-ms}") long processingTimeoutMs,
            @Value("${app.kafka.poll-interval-ms}") long pollIntervalMs) {
        this.kafkaTemplate = kafkaTemplate;
        this.mongoTemplate = mongoTemplate;
        this.objectMapper = objectMapper;
        this.topic = topic;
        this.publishTimeoutMs = publishTimeoutMs;
        this.processingTimeoutMs = processingTimeoutMs;
        this.pollIntervalMs = pollIntervalMs;
    }

    public int publishAndAwait(List<LogEvent> events) {
        List<String> eventIds = events.stream()
                .map(event -> event.eventId().toString())
                .distinct()
                .toList();
        if (eventIds.size() != events.size()) {
            throw new IllegalArgumentException("Each event in a batch must have a unique event_id");
        }

        List<CompletableFuture<SendResult<String, String>>> sends = new ArrayList<>(events.size());
        try {
            for (LogEvent event : events) {
                String payload = objectMapper.writeValueAsString(event);
                sends.add(kafkaTemplate.send(topic, event.serviceName(), payload));
            }
            CompletableFuture.allOf(sends.toArray(CompletableFuture[]::new))
                    .get(publishTimeoutMs, TimeUnit.MILLISECONDS);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IngestionUnavailableException("Interrupted while publishing log events", exception);
        } catch (ExecutionException | TimeoutException | KafkaException exception) {
            throw new IngestionUnavailableException("Could not publish log events to Kafka", exception);
        }

        awaitMongoPersistence(eventIds);
        return events.size();
    }

    private void awaitMongoPersistence(List<String> eventIds) {
        Query query = Query.query(Criteria.where("_id").in(eventIds));
        long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(processingTimeoutMs);
        while (System.nanoTime() < deadline) {
            long persisted = mongoTemplate.count(query, RawLogDocument.class);
            if (persisted == eventIds.size()) {
                return;
            }
            try {
                TimeUnit.MILLISECONDS.sleep(pollIntervalMs);
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                throw new IngestionUnavailableException("Interrupted while waiting for log persistence", exception);
            }
        }
        throw new IngestionUnavailableException(
                "Timed out waiting for the Kafka consumer to persist log events to MongoDB");
    }
}
