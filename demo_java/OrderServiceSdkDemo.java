/**
 * V3 Direct Java SDK Demo: demonstrates catching exceptions and shipping them
 * directly to TraceWise via TraceWiseClient.
 */
public class OrderServiceSdkDemo {
    public static void main(String[] args) {
        String endpoint = args.length > 0 ? args[0] : "http://127.0.0.1:8000/api/v1/events";
        TraceWiseClient client = new TraceWiseClient("order-service", endpoint, 1);
        String traceId = "trace-java-sdk-401";

        try {
            simulateOrderCreation();
        } catch (Exception e) {
            System.out.println("[Java App] Caught " + e.getClass().getSimpleName() + ", reporting to TraceWise...");
            client.captureException(e, traceId);
        }
    }

    static void simulateOrderCreation() {
        String customerEmail = null;
        if (customerEmail.isEmpty()) {
            System.out.println("Unreachable");
        }
    }
}
