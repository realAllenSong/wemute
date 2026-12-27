cask "wemute" do
  version "0.9.8"
  sha256 "214be591cb1a85ca0818a434b7c017bc323e620b1b8d88d0bc79f1f7974aded2"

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
