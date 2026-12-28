package com.fmobeen.observability.ingestion.alerts;

import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AlertPersistenceService {

    private static final String ALERT_UPSERT = """
            INSERT INTO alert_records (
                id, alert_timestamp, service_name, metric, value, z_score,
                severity, summary, first_seen_at, last_seen_at
            ) VALUES (
                :id, :timestamp, :serviceName, :metric, :value, :zScore,
                :severity, :summary, :observedAt, :observedAt
            )
            ON CONFLICT (id) DO UPDATE SET
                value = EXCLUDED.value,
                z_score = EXCLUDED.z_score,
                severity = EXCLUDED.severity,
                summary = EXCLUDED.summary,
                last_seen_at = GREATEST(alert_records.last_seen_at, EXCLUDED.last_seen_at)
            """;

    private final EntityManager entityManager;

    public AlertPersistenceService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public int persist(List<AlertObservation> observations) {
        Instant observedAt = Instant.now();
        Map<String, AlertObservation> records = new LinkedHashMap<>();
        for (AlertObservation observation : observations) {
            records.put(alertId(observation), observation);
        }
        for (Map.Entry<String, AlertObservation> entry : records.entrySet()) {
            String id = entry.getKey();
            AlertObservation observation = entry.getValue();
            Query upsert = entityManager.createNativeQuery(ALERT_UPSERT);
            upsert.setParameter("id", id);
            upsert.setParameter("timestamp", observation.timestamp());
            upsert.setParameter("serviceName", observation.serviceName());
            upsert.setParameter("metric", observation.metric());
            upsert.setParameter("value", observation.value());
            upsert.setParameter("zScore", observation.zScore());
            upsert.setParameter("severity", observation.severity());
            upsert.setParameter("summary", observation.summary());
            upsert.setParameter("observedAt", observedAt);
            upsert.executeUpdate();

            entityManager.createNativeQuery("DELETE FROM alert_trace_ids WHERE alert_id = :id")
                    .setParameter("id", id)
                    .executeUpdate();
            for (int position = 0; position < observation.traceIds().size(); position++) {
                entityManager.createNativeQuery("""
                                INSERT INTO alert_trace_ids (alert_id, position, trace_id)
                                VALUES (:id, :position, :traceId)
                                """)
                        .setParameter("id", id)
                        .setParameter("position", position)
                        .setParameter("traceId", observation.traceIds().get(position))
                        .executeUpdate();
            }
        }
        return records.size();
    }

    private String alertId(AlertObservation observation) {
        String naturalKey = observation.timestamp()
                + "|"
                + observation.serviceName().length()
                + ":"
                + observation.serviceName()
                + "|"
                + observation.metric();
        return UUID.nameUUIDFromBytes(naturalKey.getBytes(StandardCharsets.UTF_8)).toString();
    }
}
