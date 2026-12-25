# Download a YouTube video in Ruby, with the standard library:
#   ruby download.rb "https://www.youtube.com/watch?v=jNQXAC9IVRw" 1080 mp4
require "json"
require "net/http"

def call(body)
  uri = URI("https://suprsonic.ai/v1/video/download")
  headers = { "Authorization" => "Bearer #{ENV.fetch("SUPRSONIC_API_KEY")}", "Content-Type" => "application/json" }
  response = Net::HTTP.start(uri.host, uri.port, use_ssl: true, read_timeout: 180) { |http| http.post(uri.path, body.to_json, headers) }
  answer = JSON.parse(response.body)
  raise answer.dig("error", "message") || "HTTP #{response.code}" unless answer["success"]

  answer["data"]
end

url, quality, format = ARGV
data = call({ url: url, quality: quality || "720", format: format || "mp4" })
while data["status"] == "processing" # a long video: asking again is free
  sleep data["retry_after_seconds"]
  data = call({ job_id: data["job_id"] })
end

file = URI(data["download_url"])
Net::HTTP.start(file.host, file.port, use_ssl: true) do |http|
  http.request_get(file.request_uri) do |response|
    raise "The file answered HTTP #{response.code}" unless response.is_a?(Net::HTTPSuccess)

    File.open(data["filename"], "wb") { |saved| response.read_body { |piece| saved.write(piece) } }
  end
end
puts "#{data["filename"]}, #{data["quality"]}, #{data["duration_seconds"]} s"
