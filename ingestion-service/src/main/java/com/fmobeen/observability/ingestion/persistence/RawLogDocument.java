package com.fmobeen.observability.ingestion.persistence;

import com.fmobeen.observability.ingestion.events.LogEvent;
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("logs")
public record RawLogDocument(
        @Id String id,
        @Field("event_id") String eventId,
        @Field("timestamp") Instant timestamp,
        @Field("service_name") String serviceName,
        @Field("endpoint") String endpoint,
        @Field("status_code") int statusCode,
        @Field("latency_ms") double latencyMs,
        @Field("trace_id") String traceId,
        @Field("message") String message) {

    public static RawLogDocument from(LogEvent event) {
        String eventId = event.eventId().toString();
        return new RawLogDocument(
                eventId,
                eventId,
                event.timestamp(),
                event.serviceName(),
                event.endpoint(),
                event.statusCode(),
                event.latencyMs(),
                event.traceId(),
                event.message());
    }
}
