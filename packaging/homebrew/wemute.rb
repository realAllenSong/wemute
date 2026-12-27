cask "wemute" do
  version "0.9.9"
  sha256 "96987a35bc25e94bc427c90bacb44143ded16bbf4d3140eb8001115a356ef826"

  url "https://github.com/realAllenSong/wemute/releases/download/v#{version}/Wemute-#{version}-macos-arm64.zip"
  name "Wemute"
  desc "File converter for images, video, audio, documents, PDF and e-books"
  homepage "https://wemute.entropinia.com/"

  livecheck do
    url :url
    strategy :github_latest
  end

  auto_updates true
  depends_on arch: :arm64
  depends_on macos: :sequoia

  app "Wemute.app"

  zap trash: [
    "~/Library/Application Support/Wemute",
    "~/Library/Caches/com.wemute.app",
    "~/Library/Caches/Wemute",
    "~/Library/HTTPStorages/com.wemute.app",
    "~/Library/Preferences/com.wemute.app.plist",
    "~/Library/Preferences/com.wemute.Wemute.plist",
  ]
end
