import Vision
import AppKit
import CoreML
let url = URL(fileURLWithPath: CommandLine.arguments[1])
let src = CGImageSourceCreateWithURL(url as CFURL, nil)!, img = CGImageSourceCreateImageAtIndex(src, 0, nil)!
func go(_ label: String, _ set: (VNRecognizeTextRequest) -> Void) {
    let r = VNRecognizeTextRequest(); set(r)
    do { try VNImageRequestHandler(cgImage: img, options: [:]).perform([r]); print(label, "ok", (r.results ?? []).map { $0.topCandidates(1).first?.string ?? "" }) }
    catch { print(label, "ERROR", error as NSError) }
}
go("accurate") { $0.recognitionLevel = .accurate }
go("fast") { $0.recognitionLevel = .fast }
go("accurate zh") { $0.recognitionLevel = .accurate; $0.recognitionLanguages = ["zh-Hans", "en-US"] }
for d in MLComputeDevice.allComputeDevices { print("device", d) }
if let all = try? VNRecognizeTextRequest().supportedComputeStageDevices { for (stage, devices) in all { print("stage", stage.rawValue, devices); for d in devices { go("accurate on \(d)") { $0.recognitionLevel = .accurate; $0.setComputeDevice(d, for: stage) } } } }
go("accurate cpu only") { $0.recognitionLevel = .accurate; $0.usesCPUOnly = true }
for rev in VNRecognizeTextRequest.supportedRevisions { go("revision \(rev)") { $0.revision = rev } }
if #available(macOS 15, *) {
    let s = DispatchSemaphore(value: 0)
    Task { do { let r = try await RecognizeTextRequest().perform(on: img); print("new API ok", r.map { $0.topCandidates(1).first?.string ?? "" }) } catch { print("new API ERROR", error) }; s.signal() }
    s.wait()
}
