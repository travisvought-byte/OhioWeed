/* High Ground page: days-to-go line, share button and the phone RSVP bar.
   Everything here hides itself once the event is over. */
(function () {
  var START = Date.parse('2027-01-16T11:00:00-05:00');
  var END = Date.parse('2027-01-17T17:00:00-05:00');
  var now = Date.now();
  var over = now > END;
  var count = document.getElementById('sm-count');
  if (count && !over) {
    var ohio = function (t) { return new Date(t).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }); };
    var days = Math.round((Date.parse(ohio(START) + 'T12:00:00Z') - Date.parse(ohio(now) + 'T12:00:00Z')) / 864e5);
    count.textContent = now >= START ? 'Happening now: doors are open 11 AM to 5 PM.'
      : days === 0 ? 'Starts today at 11 AM.' : days === 1 ? 'Starts tomorrow at 11 AM.' : 'Starts in ' + days + ' days.';
    count.hidden = false;
  }
  var share = document.getElementById('sm-share');
  var msg = document.getElementById('sm-share-msg');
  if (share && !over) {
    var url = 'https://ohioweed.org/summit.html';
    var data = { title: 'High Ground: Ohio Cannabis Summit',
      text: 'High Ground: Ohio Cannabis Summit, Jan 16 and 17, 2027 at the Crowne Plaza Columbus North-Worthington.', url: url };
    if (navigator.share || (navigator.clipboard && window.isSecureContext)) {
      share.hidden = false;
      share.addEventListener('click', function () {
        if (navigator.share) { navigator.share(data).catch(function () {}); return; }
        navigator.clipboard.writeText(url).then(function () {
          msg.textContent = 'Link copied. Paste it anywhere to share.';
          setTimeout(function () { msg.textContent = ''; }, 6000);
        });
      });
    }
  }
  var bar = document.getElementById('sm-sticky');
  var form = document.getElementById('rsvp-form');
  if (bar && !over) {
    bar.hidden = false;
    document.body.classList.add('sm-has-sticky');
    if (form && 'IntersectionObserver' in window) {
      var hero = document.querySelector('.page-hero');
      var seen = { form: false, hero: true };
      var update = function () { bar.hidden = seen.form || seen.hero; };
      new IntersectionObserver(function (es) {
        es.forEach(function (e) { seen[e.target === form ? 'form' : 'hero'] = e.isIntersecting; });
        update();
      }).observe(form);
      if (hero) new IntersectionObserver(function (es) {
        es.forEach(function (e) { seen.hero = e.isIntersecting; }); update();
      }).observe(hero);
    }
  }
  if (over) document.querySelectorAll('.sm-plan').forEach(function (el) { el.hidden = true; });
})();
