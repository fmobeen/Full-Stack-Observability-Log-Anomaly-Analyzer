package com.fmobeen.observability.ingestion;

import static org.assertj.core.api.Assertions.assertThat;

import com.fmobeen.observability.ingestion.events.LogEvent;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class LogEventUnitTests {

    @Test
    void rejectsValuesOutsideTheExistingLogContract() {
        LogEvent invalidEvent = new LogEvent(
                UUID.randomUUID(),
                Instant.parse("2026-12-11T20:06:33Z"),
                "gateway-api",
                "/api/search",
                99,
                -1,
                "trace-123",
                "");

        try (var factory = Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();
            assertThat(validator.validate(invalidEvent))
                    .extracting(violation -> violation.getPropertyPath().toString())
                    .contains("statusCode", "latencyMs");
        }
    }
}
