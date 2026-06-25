/* ═══════════════════════════════════════
   POLYRAAGA — Scripts globaux
   ═══════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {

  /* ── AOS ── */
  if (typeof AOS !== 'undefined') {
    AOS.init({ duration: 500, once: true, offset: 40 });
  }

  /* ── Swiper carrousels ── */
  if (typeof Swiper !== 'undefined') {
    document.querySelectorAll('.poly-carousel').forEach(el => {
      new Swiper(el, {
        slidesPerView: 'auto',
        spaceBetween: 16,
        freeMode: true,
        grabCursor: true,
      });
    });
  }

  /* ── Mise à jour compteur panier (HTMX) ── */
  window.updateCartCount = function(evt) {
    try {
      const data = JSON.parse(evt.detail.xhr.responseText);
      if (data.cart_count !== undefined) {
        document.getElementById('cart-count').textContent = data.cart_count;
        const el = document.getElementById('cart-count');
        el.classList.add('poly-cart__count--bump');
        setTimeout(() => el.classList.remove('poly-cart__count--bump'), 400);
      }
    } catch(e) {}
  };

  /* ── Ticker : duplique si nécessaire pour boucle infinie ── */
  const track = document.getElementById('priceTicker');
  if (track && track.children.length > 0) {
    const clone = track.innerHTML;
    track.innerHTML = clone + clone;
  }

});