cask "wemute" do
  version "0.9.7"
  sha256 "6fc632b9daa658a81e98944f963cf27cd658479c69d16d892031d32fa21d3038"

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
