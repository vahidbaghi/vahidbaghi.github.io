/* vahidbaghi.ir — visit counting with Google Analytics.
   GTM-K9W9MBZL is the published Google tag; it sends page views (and scroll,
   outbound-click and download events) to the Analytics stream G-54VDC1KRE7.
   Every page loads lab.js or comment.js, and both add this file, so no page
   needs its own tag. Change the ID here only. */
(function () {
  if (window.__vbStats) return;
  window.__vbStats = 1;
  /* a page shown inside a post's iframe: the post itself is the visit */
  if (window.top !== window.self) return;
  /* a local copy or a preview stays out of the numbers */
  var h = location.hostname;
  if (h !== 'vahidbaghi.ir' && h !== 'www.vahidbaghi.ir') return;

  var ID = 'GTM-K9W9MBZL';
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  window.gtag('js', new Date());
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://www.googletagmanager.com/gtm.js?id=' + ID;
  (document.head || document.documentElement).appendChild(s);
})();
