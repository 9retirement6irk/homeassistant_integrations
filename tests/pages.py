"""Small, made-up pages shaped like Parfumo's markup (not copies of real pages)."""

SEARCH = """
<div class="pgrid">
  <div class="col">
    <div class="image"><img src="https://media.parfumo.com/perfumes/aa/aa1111_test-one_1200.jpg?width=200"></div>
    <div class="name"><a href="https://www.parfumo.com/Perfumes/Test_House/test-one">Test One <span class="label_a">Eau de Parfum</span></a></div>
    <div class="brand"><a href="/Perfumes/Test_House">Test House</a></div>
    <span class="release_year">(2024)</span>
  </div>
  <div class="col">
    <div class="image"><img src="/assets/images/perfume_bottle/placeholder.png"></div>
    <div class="name"><a href="/Perfumes/Test_House/test-two">Test Two</a></div>
    <div class="brand"><a href="/Perfumes/Test_House">Test House</a></div>
  </div>
  <div class="col"><div class="name"><a href="/Perfumes/Test_House/test-one">Duplicate</a></div></div>
  <div class="col"><div class="name"><a href="/Perfumes/Tops/men">Not a perfume</a></div></div>
</div>
"""

PERFUME = """
<html><head>
<meta property="og:title" content="Test One by Test House">
<meta property="og:image" content="https://media.parfumo.com/perfume_social/aa/aa1111_test-one_1200.jpg">
</head><body>
<h1 class="p_name_h1">Test One
  <span itemprop="brand"><span itemprop="name">Test House</span></span>
  <a href="/Release_Years/2024">2024</a><span class="p_con">Eau de Parfum</span></h1>
<div class="notes_list">
  <div class="nb_t"><span class="clickable_note_img"><img alt="Bergamot"></span><span class="clickable_note_img"><img alt="Cardamom"></span></div>
  <div class="nb_m"><span class="clickable_note_img"><img alt="Iris"></span></div>
  <div class="nb_b"><span class="clickable_note_img"><img alt="Sandalwood"></span><span class="clickable_note_img"><img alt="Bergamot"></span></div>
</div>
<div class="s-circle-container"><span class="text-xs">Woody</span></div>
<div class="s-circle-container"><span class="text-xs">Spicy</span></div>
<div class="s-circle-container"><span class="text-xs">Woody</span></div>
<span class="rating-score blue">7,9</span><span class="rating-score pink">6.5</span>
<span class="rating-score purple">6.1</span><span class="rating-score green">8</span>
<script>$.post('/action/perfume/get_classification_chart.php', {type: 'pie', p: 12345, h: '0123456789abcdef0123456789abcdef'});
var csrf = {csrf_key: 'tok123'};</script>
</body></html>
"""

SPARSE = """<html><head><meta property="og:title" content="Fresh Release by New Brand"></head>
<body><h1 class="p_name_h1">Fresh Release</h1></body></html>"""

CHART = """
<div class="pchart-title">Season</div><div aria-label="Fall 40%, Winter 35%, Spring 15%, Summer 10%"></div>
<div class="pchart-title">Occasion</div><div aria-label="Evening 50%, Daily 50%"></div>
<div class="pchart-title">Type</div><div aria-label="Woody 60%, Spicy 40%"></div>
<div class="pchart-title">Empty</div>
"""
