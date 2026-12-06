# Release checks

Freeze the source commit, package versions, checksummed download manifests, evidence, and supported platform table together.

1. Run the public first-drive command from a clean checkout on Windows and Ubuntu. CI must exercise the same command and the custom rover path. Check the CPU backend, seam crossing, braking, contact, and IMU samples in the output.
2. Review code and asset licenses separately. Use the repository MIT license for authored RILLE materials and preserve the notices for the Apache-2.0 solver patch. Review the exact native inventory for redistribution before posting either package. Keep private observations, truth, model weights, credentials, and restricted terrain outside public Git and release assets.
3. Verify the three versioned downloads from a signed-out session. Publish SHA-256 digests, total disk space needed, and corresponding source and runtime pins. Keep historical rebuild inputs separate from the ready-to-run atlas.
4. Verify and run each native package on Windows 11 RTX and Ubuntu RTX. The tile 11/14 two-rover smoke passed on both platforms, including with the complete 441-tile payload installed. For broader full-map qualification, have an independent tester drive a supported route outside the sample footprint. Record wheel contact, braking, camera and telemetry delivery, actual GPU backends and peak system RAM and VRAM. Document the tested hardware.
5. Review every paper result marked reproducible against its command, input hashes, and result receipt. Keep authored portable dynamics, rendered sensors, native Atlas and map reconstruction measurements tied to their own workloads.

The three-download release is ready when these gates pass. Track failed attempts and the exact unresolved check in the release notes.
