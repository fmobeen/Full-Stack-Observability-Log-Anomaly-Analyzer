package com.fmobeen.observability.ingestion.alerts;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(
        name = "alert_records",
        indexes = @Index(name = "idx_alert_records_service_timestamp", columnList = "service_name, alert_timestamp"))
public class AlertRecord {

    @Id
    @Column(length = 36)
    private String id;

    @Column(name = "alert_timestamp", nullable = false)
    private Instant timestamp;

    @Column(name = "service_name", nullable = false, length = 100)
    private String serviceName;

    @Column(nullable = false, length = 32)
    private String metric;

    @Column(nullable = false)
    private double value;

    @Column(name = "z_score", nullable = false)
    private double zScore;

    @Column(nullable = false, length = 16)
    private String severity;

    @Column(nullable = false, length = 500)
    private String summary;

    @ElementCollection(fetch = FetchType.EAGER)
    @CollectionTable(name = "alert_trace_ids", joinColumns = @JoinColumn(name = "alert_id"))
    @OrderColumn(name = "position")
    @Column(name = "trace_id", nullable = false, length = 128)
    private List<String> traceIds = new ArrayList<>();

    @Column(name = "first_seen_at", nullable = false, updatable = false)
    private Instant firstSeenAt;

    @Column(name = "last_seen_at", nullable = false)
    private Instant lastSeenAt;

    protected AlertRecord() {}

    AlertRecord(String id) {
        this.id = id;
    }

    void update(AlertObservation observation, Instant observedAt) {
        timestamp = observation.timestamp();
        serviceName = observation.serviceName();
        metric = observation.metric();
        value = observation.value();
        zScore = observation.zScore();
        severity = observation.severity();
        summary = observation.summary();
        traceIds.clear();
        traceIds.addAll(observation.traceIds());
        if (firstSeenAt == null) {
            firstSeenAt = observedAt;
        }
        lastSeenAt = observedAt;
    }

    public String getId() {
        return id;
    }

    public Instant getTimestamp() {
        return timestamp;
    }

    public String getServiceName() {
        return serviceName;
    }

    public String getMetric() {
        return metric;
    }

    public double getValue() {
        return value;
    }

    public double getZScore() {
        return zScore;
    }

    public String getSeverity() {
        return severity;
    }

    public String getSummary() {
        return summary;
    }

    public List<String> getTraceIds() {
        return List.copyOf(traceIds);
    }

    public Instant getFirstSeenAt() {
        return firstSeenAt;
    }

    public Instant getLastSeenAt() {
        return lastSeenAt;
    }
}
