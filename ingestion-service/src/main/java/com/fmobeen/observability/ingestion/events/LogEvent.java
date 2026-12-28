package com.fmobeen.observability.ingestion.events;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.UUID;
import tools.jackson.databind.PropertyNamingStrategies;
import tools.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record LogEvent(
        @NotNull UUID eventId,
        @NotNull Instant timestamp,
        @NotBlank @Size(max = 100) String serviceName,
        @NotBlank @Size(max = 500) String endpoint,
        @Min(100) @Max(599) int statusCode,
        @DecimalMin("0.0") @DecimalMax("3600000.0") double latencyMs,
        @NotBlank @Size(max = 128) String traceId,
        @NotNull @Size(max = 4000) String message) {
}
