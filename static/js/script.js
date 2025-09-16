// Get video element
const video = document.getElementById('video');
const statusText = document.getElementById('status');

// Start webcam
navigator.mediaDevices.getUserMedia({ video: true })
    .then(stream => video.srcObject = stream)
    .catch(err => console.error("Camera error:", err));

// Capture a frame every 3 seconds and send to backend for face recognition
setInterval(() => {
    if (!video.srcObject) return;

    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob(blob => {
        const formData = new FormData();
        formData.append('frame', blob, 'frame.jpg');

        fetch('/mark_attendance', {
            method: 'POST',
            body: formData
        })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                statusText.innerHTML = `<span class="text-success">Attendance marked successfully!</span>`;
            } else if (data.status === 'already') {
                statusText.innerHTML = `<span class="text-info">Attendance already marked.</span>`;
            } else {
                statusText.innerHTML = `<span class="text-danger">Face not recognized.</span>`;
            }
        })
        .catch(err => console.error(err));
    }, 'image/jpeg');
}, 3000); // every 3 seconds
