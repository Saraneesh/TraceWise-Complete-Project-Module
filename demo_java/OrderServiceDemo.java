import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

/**
 * Synthetic Java microservice demo that produces realistic chained failures
 * (payment-service timeout -> order-service NullPointerException -> api-gateway 502)
 * for demonstrating TraceWise V1 (log upload), V2 (log watcher), and V3 (SDK).
 */
public class OrderServiceDemo {
    private static final DateTimeFormatter FMT =
        DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneOffset.UTC);

    static void log(String level, String service, String message) {
        String ts = FMT.format(Instant.now());
        System.out.println(ts + " " + level + " " + service + " " + message);
    }

    static void processPayment(String traceId) throws Exception {
        log("INFO", "payment-service", "Charging card for order 4812 trace_id=" + traceId);
        Thread.sleep(200);
        log("ERROR", "payment-service", "TimeoutError: Payment gateway request timed out after 3000ms trace_id=" + traceId);
        throw new RuntimeException("Payment gateway timeout");
    }

    static void createOrder(String traceId) {
        log("INFO", "order-service", "Creating order 4812 trace_id=" + traceId);
        try {
            processPayment(traceId);
        } catch (Exception e) {
            log("ERROR", "order-service", "NullPointerException in OrderService.java:25 trace_id=" + traceId);
            log("ERROR", "api-gateway", "Upstream 502 Bad Gateway from order-service trace_id=" + traceId);
        }
    }

    public static void main(String[] args) {
        String traceId = "trace-java-demo-101";
        log("INFO", "auth-service", "User login successful trace_id=" + traceId);
        log("INFO", "api-gateway", "Incoming POST /orders trace_id=" + traceId);
        createOrder(traceId);
    }
}
