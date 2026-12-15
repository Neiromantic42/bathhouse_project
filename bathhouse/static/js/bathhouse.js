(function () {
    var doc = document.documentElement;
    doc.classList.add('js');
    var header = document.querySelector('.header');
    var burger = document.getElementById('burger');
    var nav = document.getElementById('nav');

    // Мобильное меню + блокировка прокрутки фона
    var lockY = 0;

    function setMenu(open) {
        if (open === nav.classList.contains('is-open')) return;

        var s = document.body.style;
        if (open) {
            lockY = window.scrollY;          // запоминаем позицию страницы
            s.position = 'fixed';            // «замораживаем» фон
            s.top = -lockY + 'px';
            s.left = '0';
            s.right = '0';
            s.width = '100%';
        } else {
            s.position = s.top = s.left = s.right = s.width = '';
            window.scrollTo({top: lockY, left: 0, behavior: 'instant'}); // возвращаем на то же место
        }

        nav.classList.toggle('is-open', open);
        header.classList.toggle('is-open', open);
        burger.setAttribute('aria-expanded', open);
        burger.setAttribute('aria-label', open ? 'Закрыть меню' : 'Открыть меню');
    }

    burger.addEventListener('click', function () {
        setMenu(!nav.classList.contains('is-open'));
    });
    nav.addEventListener('click', function (e) {
        if (e.target.closest('a')) setMenu(false);
    });
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') setMenu(false);
    });

    // Если экран стал широким (поворот планшета), закрываем меню и снимаем блокировку
    window.matchMedia('(min-width: 961px)').addEventListener('change', function (e) {
        if (e.matches) setMenu(false);
    });

    // Шапка получает фон при прокрутке
    function onScroll() {
        header.classList.toggle('is-scrolled', window.scrollY > 40);
    }

    window.addEventListener('scroll', onScroll, {passive: true});
    onScroll();

    // Мягкое появление блоков
    var items = document.querySelectorAll('.reveal');
    if ('IntersectionObserver' in window) {
        var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (en) {
                if (en.isIntersecting) {
                    en.target.classList.add('is-visible');
                    io.unobserve(en.target);
                }
            });
        }, {threshold: 0.15});
        items.forEach(function (el) {
            io.observe(el);
        });
    } else {
        items.forEach(function (el) {
            el.classList.add('is-visible');
        });
    }

    // Лайтбокс галереи
    var gallery = document.querySelector('.gallery');

    if (gallery) {
        var lightbox = document.createElement('div');
        lightbox.className = 'lightbox';
        lightbox.innerHTML = `
            <button class="lightbox__close" aria-label="Закрыть">&times;</button>
            <img class="lightbox__image" src="" alt="">
        `;
        document.body.appendChild(lightbox);

        var lightboxImage = lightbox.querySelector('.lightbox__image');
        var closeButton = lightbox.querySelector('.lightbox__close');

        function closeLightbox() {
            lightbox.classList.remove('is-open');
            document.body.style.overflow = '';
        }

        gallery.addEventListener('click', function (e) {
            var link = e.target.closest('.gallery__item[data-full]');
            if (!link || !link.dataset.full) return;

            e.preventDefault();
            lightboxImage.src = link.dataset.full;
            lightboxImage.alt = link.querySelector('img')?.alt || '';
            lightbox.classList.add('is-open');
            document.body.style.overflow = 'hidden';
        });

        closeButton.addEventListener('click', closeLightbox);

        lightbox.addEventListener('click', function (e) {
            if (e.target === lightbox) closeLightbox();
        });

        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') closeLightbox();
        });
    }
})();