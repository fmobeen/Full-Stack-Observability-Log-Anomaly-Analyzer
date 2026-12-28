package com.fmobeen.observability.ingestion.metrics;

import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class IngestionMetrics {

    private final Counter ingestedEvents;
    private final Counter processedEvents;
    private final Counter processingErrors;
    private final Timer consumerProcessing;

    public IngestionMetrics(MeterRegistry registry) {
        ingestedEvents = Counter.builder("app.log.events.ingested")
                .description("Log events accepted by the ingestion API")
                .register(registry);
        processedEvents = Counter.builder("app.log.events.processed")
                .description("Log events persisted by the Kafka consumer")
                .register(registry);
        processingErrors = Counter.builder("app.kafka.consumer.processing.errors")
                .description("Kafka consumer processing attempts that failed")
                .register(registry);
        consumerProcessing = Timer.builder("app.kafka.consumer.processing")
                .description("Time spent validating and persisting each consumed event")
                .publishPercentileHistogram()
                .register(registry);
    }

    public void eventsIngested(long count) {
        ingestedEvents.increment(count);
    }

    public void eventProcessed(long elapsedNanos) {
        processedEvents.increment();
        consumerProcessing.record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void processingFailed() {
        processingErrors.increment();
    }
}
