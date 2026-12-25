// Download a YouTube video in Java 17 or newer, with nothing to install:
//   java Download.java "https://www.youtube.com/watch?v=jNQXAC9IVRw" 1080 mp4
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse.BodyHandlers;
import java.nio.file.Path;
import java.time.Duration;
import java.util.regex.Pattern;

public class Download {
    static final HttpClient HTTP = HttpClient.newHttpClient();

    /** The API's answer to one request, as text. */
    static String call(String body) throws Exception {
        var request = HttpRequest.newBuilder(URI.create("https://suprsonic.ai/v1/video/download"))
            .header("Authorization", "Bearer " + System.getenv("SUPRSONIC_API_KEY"))
            .header("Content-Type", "application/json")
            .timeout(Duration.ofMinutes(3))
            .POST(HttpRequest.BodyPublishers.ofString(body)).build();
        var answer = HTTP.send(request, BodyHandlers.ofString()).body();
        if (!"true".equals(field(answer, "success"))) throw new Exception(field(answer, "message"));
        return answer;
    }

    /** One field of the answer. In your own project read it with the JSON library you already have. */
    static String field(String json, String name) {
        var found = Pattern.compile("\"" + name + "\"\\s*:\\s*(?:\"((?:[^\"\\\\]|\\\\.)*)\"|([^,}\\s]+))").matcher(json);
        if (!found.find()) return "";
        return found.group(1) == null ? found.group(2) : found.group(1).replace("\\/", "/").replace("\\u0026", "&");
    }

    public static void main(String[] asked) throws Exception {
        var answer = call("{\"url\": \"%s\", \"quality\": \"%s\", \"format\": \"%s\"}".formatted(
            asked[0], asked.length > 1 ? asked[1] : "720", asked.length > 2 ? asked[2] : "mp4"));
        while (field(answer, "status").equals("processing")) { // a long video: asking again is free
            Thread.sleep((long) (Double.parseDouble(field(answer, "retry_after_seconds")) * 1000));
            answer = call("{\"job_id\": \"%s\"}".formatted(field(answer, "job_id")));
        }
        var file = Path.of(field(answer, "filename"));
        HTTP.send(HttpRequest.newBuilder(URI.create(field(answer, "download_url"))).build(), BodyHandlers.ofFile(file));
        System.out.println(file + ", " + field(answer, "quality"));
    }
}
