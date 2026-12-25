// Download a YouTube video in C#, with nothing but .NET 10:
//   dotnet run Download.cs "https://www.youtube.com/watch?v=jNQXAC9IVRw" 1080 mp4
#:property PublishAot=false
using System.Net.Http.Json;
using System.Text.Json.Nodes;

using var http = new HttpClient { Timeout = TimeSpan.FromMinutes(3) };

async Task<JsonNode> Call(JsonObject body)
{
    using var request = new HttpRequestMessage(HttpMethod.Post, "https://suprsonic.ai/v1/video/download")
    {
        Content = JsonContent.Create(body),
        Headers = { { "Authorization", $"Bearer {Environment.GetEnvironmentVariable("SUPRSONIC_API_KEY")}" } },
    };
    using var response = await http.SendAsync(request);
    var answer = JsonNode.Parse(await response.Content.ReadAsStringAsync())!;
    if ((bool?)answer["success"] != true) throw new Exception((string?)answer["error"]?["message"] ?? $"HTTP {(int)response.StatusCode}");
    return answer["data"]!;
}

var data = await Call(new() { ["url"] = args[0], ["quality"] = args.ElementAtOrDefault(1) ?? "720", ["format"] = args.ElementAtOrDefault(2) ?? "mp4" });
while ((string?)data["status"] == "processing") // a long video: asking again is free
{
    await Task.Delay(TimeSpan.FromSeconds((double)data["retry_after_seconds"]!));
    data = await Call(new() { ["job_id"] = (string?)data["job_id"] });
}
var name = (string)data["filename"]!;
await using (var file = File.Create(name))
await using (var arriving = await http.GetStreamAsync((string)data["download_url"]!))
    await arriving.CopyToAsync(file);
Console.WriteLine($"{name}, {data["quality"]}, {data["duration_seconds"]} s");
