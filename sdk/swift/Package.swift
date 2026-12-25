// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "SkywatchKit",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "SkywatchKit", targets: ["SkywatchKit"])],
    targets: [
        .target(name: "SkywatchKit"),
        .testTarget(name: "SkywatchKitTests", dependencies: ["SkywatchKit"]),
    ]
)
