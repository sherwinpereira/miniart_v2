document.addEventListener("DOMContentLoaded", () => {

    const carousels = document.querySelectorAll(
        ".editorial-carousel"
    );

    const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    );

    carousels.forEach(carousel => {

        const track = carousel.querySelector(
            ".editorial-carousel-track"
        );

        const slides = Array.from(
            track.querySelectorAll(".editorial-carousel-slide")
        );

        const controls = carousel.querySelector(
            "[data-carousel-controls]"
        );

        if (slides.length <= 1 || !controls) {
            return;
        }

        const prevButton = carousel.querySelector(
            "[data-carousel-prev]"
        );

        const nextButton = carousel.querySelector(
            "[data-carousel-next]"
        );

        const dotsContainer = carousel.querySelector(
            "[data-carousel-dots]"
        );

        const playButton = carousel.querySelector(
            "[data-carousel-play]"
        );

        const interval = 5000;

        const autoplay =
            carousel.dataset.autoplay === "true";

        let playing = autoplay && !reducedMotion.matches;
        let hovering = false;

        let onScreen = !("IntersectionObserver" in window);

        let positions = [];


        // Calculate the available scroll positions

        function calculatePositions() {

            const maxScroll = Math.max(
                0,
                track.scrollWidth - track.clientWidth
            );

            const firstOffset = slides[0].offsetLeft;

            const result = [];

            slides.forEach(slide => {

                const position = Math.min(
                    slide.offsetLeft - firstOffset,
                    maxScroll
                );

                if (
                    !result.length ||
                    Math.abs(
                        result[result.length - 1] - position
                    ) > 1
                ) {
                    result.push(position);
                }

            });

            return result;
        }


        // Determine the currently displayed image

        function getCurrentIndex() {

            let index = 0;
            let distance = Infinity;

            positions.forEach((position, i) => {

                const difference = Math.abs(
                    track.scrollLeft - position
                );

                if (difference < distance) {
                    distance = difference;
                    index = i;
                }

            });

            return index;
        }


        // Update navigation dots

        function updateDots() {

            const current = getCurrentIndex();

            dotsContainer
                .querySelectorAll(".carousel-dot")
                .forEach((dot, index) => {

                    dot.classList.toggle(
                        "active",
                        index === current
                    );

                    if (index === current) {
                        dot.setAttribute(
                            "aria-current",
                            "true"
                        );
                    } else {
                        dot.removeAttribute("aria-current");
                    }

                });
        }


        // Scroll to a position

        function goTo(index) {

            if (positions.length <= 1) {
                return;
            }

            // Circular navigation
            index = (
                index + positions.length
            ) % positions.length;

            track.scrollTo({
                left: positions[index],
                behavior: reducedMotion.matches
                    ? "auto"
                    : "smooth"
            });
        }


        function next() {
            goTo(getCurrentIndex() + 1);
        }


        function previous() {
            goTo(getCurrentIndex() - 1);
        }


        // Generate navigation dots

        function createDots() {

            dotsContainer.replaceChildren();

            positions.forEach((position, index) => {

                const dot = document.createElement("button");

                dot.type = "button";

                dot.className = "carousel-dot";

                dot.setAttribute(
                    "aria-label",
                    `Show image position ${index + 1}`
                );

                dot.addEventListener("click", () => {
                    goTo(index);
                });

                dotsContainer.appendChild(dot);

            });

            updateDots();
        }


        // Pause / Play control

        function updatePlayButton() {

            playButton.hidden = !autoplay;

            playButton.textContent = playing
                ? "Pause"
                : "Play";

            playButton.setAttribute(
                "aria-label",
                playing
                    ? "Pause automatic sliding"
                    : "Resume automatic sliding"
            );
        }


        // Refresh when viewport size changes

        function refresh() {

            positions = calculatePositions();

            controls.hidden = positions.length <= 1;

            createDots();

            updatePlayButton();

        }


        // Manual navigation

        prevButton.addEventListener("click", previous);

        nextButton.addEventListener("click", next);

        track.addEventListener("scroll", updateDots, {
            passive: true
        });


        // Pause on hover

        carousel.addEventListener("mouseenter", () => {
            hovering = true;
        });

        carousel.addEventListener("mouseleave", () => {
            hovering = false;
        });


        // Pause / Play button

        playButton.addEventListener("click", () => {

            playing = !playing;

            updatePlayButton();

        });


        // Avoid automatic sliding outside the viewport

        if ("IntersectionObserver" in window) {

            const observer = new IntersectionObserver(
                entries => {
                    onScreen = entries[0].isIntersecting;
                },
                {
                    threshold: 0.25
                }
            );

            observer.observe(carousel);

        }


        // Respect reduced-motion preferences

        reducedMotion.addEventListener("change", event => {

            if (event.matches) {
                playing = false;
                updatePlayButton();
            }

        });


        // Responsive layout adjustments

        if ("ResizeObserver" in window) {

            const resizeObserver = new ResizeObserver(
                refresh
            );

            resizeObserver.observe(track);

        } else {

            window.addEventListener("resize", refresh);

        }


        // Automatic sliding

        if (autoplay) {

            setInterval(() => {

                if (
                    !playing ||
                    hovering ||
                    carousel.matches(":focus-within") ||
                    !onScreen ||
                    document.hidden ||
                    positions.length <= 1
                ) {
                    return;
                }

                next();

            }, interval);

        }


        // Initialize

        refresh();

    });

});