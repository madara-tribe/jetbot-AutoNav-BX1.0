import cv2


def main():
    cap = cv2.VideoCapture(
        0
    )  # usually 0 for JetBot CSI camera via nvarguscamerasrc→v4l2 loopback or USB cam
    if not cap.isOpened():
        print("Failed to open camera")
        return

    print("Camera opened. Reading 10 frames...")
    for i in range(10):
        ret, frame = cap.read()
        if not ret:
            print(f"Failed to read frame {i}")
            break
        print(f"Frame {i} shape:", frame.shape)

    cap.release()
    print("Done.")


if __name__ == "__main__":
    main()
