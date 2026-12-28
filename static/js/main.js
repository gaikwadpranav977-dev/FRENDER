document.addEventListener('DOMContentLoaded', () => {
    console.log('FRENDER universe initialized.');

    const photoInput = document.getElementById('id_profile_photo');
    const previewImage = document.getElementById('preview-image');
    const previewLabel = document.getElementById('preview-label');

    if (photoInput && previewImage && previewLabel) {
        photoInput.addEventListener('change', () => {
            const file = photoInput.files[0];

            if (!file) {
                return;
            }

            if (!file.type.startsWith('image/')) {
                photoInput.value = '';
                alert('Please choose a valid image file.');
                return;
            }

            const reader = new FileReader();

            reader.onload = (event) => {
                previewImage.src = event.target.result;
                previewImage.hidden = false;
                previewLabel.textContent = 'Selected photo preview';
            };

            reader.readAsDataURL(file);
        });
    }
});
