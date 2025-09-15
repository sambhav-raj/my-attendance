const video = document.getElementById('video');
const resultDiv = document.getElementById('result');

// Start webcam
navigator.mediaDevices.getUserMedia({ video: true })
.then(stream => video.srcObject = stream)
.catch(err => console.error(err));

document.getElementById('capture').addEventListener('click', () => {
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0);

    canvas.toBlob(blob => {
        const formData = new FormData();
        formData.append('photo', blob, 'live.jpg');

        fetch('/attendance', {
            method: 'POST',
            body: formData
        })
        .then(res => res.json())
        .then(data => {
            resultDiv.innerText = data.message;
            if(data.success){
                resultDiv.className = 'text-success';
            } else {
                resultDiv.className = 'text-danger';
            }
        })
        .catch(err => console.error(err));
    }, 'image/jpeg');
});
