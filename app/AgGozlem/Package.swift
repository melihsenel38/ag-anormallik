// swift-tools-version:5.10
import PackageDescription

let package = Package(
    name: "AgGozlem",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(name: "AgGozlem", path: "Sources/AgGozlem")
    ]
)
