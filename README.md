# CardVault iOS Demo

This repository contains an Xcode SwiftUI demo app: CardVault AI (iOS). The demo app lets you capture front and back images of a card, run a mock AI grader (demo mode) that returns a decimal grade and attribute scores, and displays a colorful decorated result screen with animations and confetti.

This branch will also include an example iOS project with the following features:

- Live camera capture (front + back) using UIImagePickerController (prototype) or optional AVCaptureSession for auto-capture.
- Demo grader (MockGrader) for offline demoing.
- Grader API client (GraderAPI) for integration with a server grading endpoint.
- Decorative result UI with gradient backgrounds, animated distribution bars, attribute badges, and confetti.

Quick start

1. Open this repo in Xcode after the branch is pushed.
2. Add `Privacy - Camera Usage Description` to Info.plist: "Allow the camera to capture card images for grading.".
3. Build and run on a real iPhone to use the camera. The app starts in Demo mode by default.

License: MIT
