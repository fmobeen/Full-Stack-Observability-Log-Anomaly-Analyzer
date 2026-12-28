package com.fmobeen.observability.ingestion.persistence;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ResponseStatus;

@ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
public class IngestionUnavailableException extends RuntimeException {

    public IngestionUnavailableException(String message) {
        super(message);
    }

    public IngestionUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
