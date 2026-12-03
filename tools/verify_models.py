"""Load local checksum-verified AI models without processing camera input."""
from backend.landmarks import MediaPipeTasks
from backend.identity import OpenCVIdentity

tasks = MediaPipeTasks()
tasks._load("face")
tasks._load("hand")
identity = OpenCVIdentity()
identity._models()
print("YuNet, SFace, MediaPipe Face Landmarker, and MediaPipe Hand Landmarker loaded locally.")
