import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SmokeTest {

    public static void main(String[] args) throws Exception {

        String url = args[0];

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(15))
                .GET()
                .build();

        long start = System.nanoTime();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        long duration = (System.nanoTime() - start) / 1_000_000;

        System.out.println("URL: " + url);
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Response time: " + duration + " ms");

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected HTTP 200, got " + response.statusCode()
            );
        }

        if (!response.body().contains("<h1>DevSecOps Demo")) {
            throw new IllegalStateException(
                    "Expected application content not found"
            );
        }

        System.out.println("Smoke test passed");
    }
}