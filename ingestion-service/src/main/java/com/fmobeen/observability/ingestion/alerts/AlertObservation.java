package com.fmobeen.observability.ingestion.alerts;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;
import tools.jackson.databind.PropertyNamingStrategies;
import tools.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record AlertObservation(
        @NotNull Instant timestamp,
        @NotBlank @Size(max = 100) String serviceName,
        @NotBlank @Pattern(regexp = "latency_ms|5xx_error_rate|request_volume") String metric,
        @NotNull @DecimalMin("0.0") Double value,
        @NotNull Double zScore,
        @NotBlank @Pattern(regexp = "WARNING|CRITICAL") String severity,
        @NotBlank @Size(max = 500) String summary,
        @NotNull @Size(max = 20) List<@NotBlank @Size(max = 128) String> traceIds) {
}
