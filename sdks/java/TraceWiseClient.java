import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Instant;

/**
 * V3 Direct Java Application SDK for TraceWise (zero external dependencies, Java 11+).
 */
public class TraceWiseClient {
    private final String apiUrl;
    private final String service;
    private final int workspaceId;
    private final HttpClient httpClient = HttpClient.newHttpClient();

    public TraceWiseClient(String service, String apiUrl, int workspaceId) {
        this.service = service;
        this.apiUrl = apiUrl;
        this.workspaceId = workspaceId;
    }

    public void captureException(Exception e, String traceId) {
        String excType = e.getClass().getSimpleName();
        StackTraceElement[] stack = e.getStackTrace();
        String fileRef = stack.length > 0
            ? stack[0].getFileName() + ":" + stack[0].getLineNumber()
            : "";

        String message = (e.getMessage() != null ? e.getMessage() : excType)
            .replace("\"", "\\\"");

        String json = String.format(
            "{\"workspace_id\":%d,\"timestamp\":\"%s\",\"service\":\"%s\",\"severity\":\"ERROR\","
            + "\"message\":\"%s\",\"exception_type\":\"%s\",\"file_ref\":\"%s\",\"trace_id\":\"%s\"}",
            workspaceId, Instant.now().toString(), service, message, excType, fileRef,
            traceId != null ? traceId : ""
        );

        try {
            HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(apiUrl))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();
            httpClient.send(req, HttpResponse.BodyHandlers.ofString());
        } catch (Exception sendErr) {
            System.err.println("[TraceWise SDK] Failed to send event: " + sendErr.getMessage());
        }
    }
}
