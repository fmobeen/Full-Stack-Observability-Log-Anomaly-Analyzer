package com.fmobeen.observability.ingestion.events;

import com.fmobeen.observability.ingestion.persistence.RawLogDocument;
import com.fmobeen.observability.ingestion.metrics.IngestionMetrics;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import java.util.Set;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import tools.jackson.databind.ObjectMapper;

@Component
public class LogEventListener {

    private final MongoTemplate mongoTemplate;
    private final ObjectMapper objectMapper;
    private final Validator validator;
    private final IngestionMetrics metrics;

    public LogEventListener(
            MongoTemplate mongoTemplate,
            ObjectMapper objectMapper,
            Validator validator,
            IngestionMetrics metrics) {
        this.mongoTemplate = mongoTemplate;
        this.objectMapper = objectMapper;
        this.validator = validator;
        this.metrics = metrics;
    }

    @KafkaListener(topics = "${app.kafka.topic}", groupId = "${spring.kafka.consumer.group-id}")
    public void consume(String payload) throws Exception {
        long startedAt = System.nanoTime();
        try {
            LogEvent event = objectMapper.readValue(payload, LogEvent.class);
            Set<ConstraintViolation<LogEvent>> violations = validator.validate(event);
            if (!violations.isEmpty()) {
                throw new ConstraintViolationException(violations);
            }
            mongoTemplate.save(RawLogDocument.from(event));
            metrics.eventProcessed(System.nanoTime() - startedAt);
        } catch (Exception exception) {
            metrics.processingFailed();
            throw exception;
        }
    }
}
