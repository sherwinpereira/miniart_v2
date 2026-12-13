document.addEventListener("DOMContentLoaded", () => {

    const toasts = document.querySelectorAll(".toast");

    setTimeout(() => {
        toasts.forEach(toast => {

            toast.style.transition = "0.5s ease";
            toast.style.opacity = "0";
            toast.style.transform = "translateX(100%)";

            setTimeout(() => {
                toast.remove();
            }, 500);

        });

    }, 2500);

});