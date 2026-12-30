/* First Warn Live Radar
   Reads NWS NEXRAD Level III files straight from NOAA's public cloud copy (Unidata / AWS Open Data),
   decodes them in the visitor's browser and draws them with WebGL. No server, no keys.
   Used by radar.html. Add ?embed=1 for just the radar, ?site=KPAH&product=vel&tilt=0 to start somewhere else. */
(function () {
'use strict';
const BUCKET = 'https://unidata-nexrad-level3.s3.amazonaws.com/';
const SITES = [["KABR","Aberdeen, SD",45.4558,-98.4131],
["KABX","Albuquerque, NM",35.1497,-106.8233],
["KAKQ","Norfolk, VA",36.9839,-77.0075],
["KAMA","Amarillo, TX",35.2333,-101.7089],
["KAMX","Miami, FL",25.6106,-80.4131],
["KAPX","Gaylord, MI",44.9072,-84.7197],
["KARX","La Crosse, WI",43.8228,-91.1911],
["KATX","Seattle, WA",48.1947,-122.4944],
["KBBX","Sacramento North, CA",39.4961,-121.6317],
["KBGM","Binghamton, NY",42.1997,-75.985],
["KBHX","Eureka, CA",40.4983,-124.2919],
["KBIS","Bismarck, ND",46.7708,-100.7603],
["KBLX","Billings, MT",45.8539,-108.6061],
["KBMX","Birmingham, AL",33.1719,-86.7697],
["KBOX","Boston, MA",41.9558,-71.1375],
["KBRO","Brownsville, TX",25.9156,-97.4186],
["KBUF","Buffalo, NY",42.9486,-78.7369],
["KBYX","Key West, FL",24.5969,-81.7033],
["KCAE","Columbia, SC",33.9486,-81.1186],
["KCBW","Caribou, ME",46.0392,-67.8069],
["KCBX","Boise, ID",43.4908,-116.2344],
["KCCX","State College, PA",40.9231,-78.0039],
["KCLE","Cleveland, OH",41.4131,-81.86],
["KCLX","Charleston, SC",32.6556,-81.0422],
["KCRP","Corpus Christi, TX",27.7839,-97.5108],
["KCXX","Burlington, VT",44.5111,-73.1664],
["KCYS","Cheyenne, WY",41.1519,-104.8061],
["KDAX","Sacramento, CA",38.5011,-121.6767],
["KDDC","Dodge City, KS",37.7608,-99.9683],
["KDFX","Del Rio, TX",29.2725,-100.2803],
["KDGX","Jackson, MS",32.28,-89.9844],
["KDIX","Philadelphia, PA",39.9469,-74.4111],
["KDLH","Duluth, MN",46.8369,-92.2097],
["KDMX","Des Moines, IA",41.7311,-93.7228],
["KDOX","Dover, DE",38.8256,-75.44],
["KDTX","Detroit, MI",42.6997,-83.4717],
["KDVN","Quad Cities, IA",41.6117,-90.5808],
["KDYX","Abilene, TX",32.5383,-99.2542],
["KEAX","Kansas City, MO",38.8103,-94.2642],
["KEMX","Tucson, AZ",31.8936,-110.6303],
["KENX","Albany, NY",42.5864,-74.0644],
["KEOX","Fort Novosel, AL",31.4603,-85.4594],
["KEPZ","El Paso, TX",31.8731,-106.6975],
["KESX","Las Vegas, NV",35.7011,-114.8914],
["KEVX","Eglin AFB, FL",30.5642,-85.9214],
["KEWX","San Antonio, TX",29.7036,-98.0281],
["KEYX","Edwards AFB, CA",35.0978,-117.56],
["KFCX","Roanoke, VA",37.0242,-80.2742],
["KFDR","Frederick, OK",34.3622,-98.9761],
["KFDX","Cannon AFB, NM",34.6353,-103.6294],
["KFFC","Atlanta, GA",33.3633,-84.5658],
["KFSD","Sioux Falls, SD",43.5878,-96.7289],
["KFSX","Flagstaff, AZ",34.5744,-111.1983],
["KFTG","Denver, CO",39.7867,-104.5453],
["KFWS","Dallas, TX",32.5728,-97.3028],
["KGGW","Glasgow, MT",48.2064,-106.6242],
["KGJX","Grand Junction, CO",39.0622,-108.2131],
["KGLD","Goodland, KS",39.3669,-101.7],
["KGRB","Green Bay, WI",44.4983,-88.1111],
["KGRK","Central Texas, TX",30.7217,-97.3828],
["KGRR","Grand Rapids, MI",42.8939,-85.5447],
["KGSP","Greenville, SC",34.8831,-82.2203],
["KGWX","Columbus AFB, MS",33.8967,-88.3289],
["KGYX","Portland, ME",43.8914,-70.2569],
["KHDC","New Orleans, LA",30.519,-90.407],
["KHDX","Holloman AFB, NM",33.0764,-106.1222],
["KHGX","Houston, TX",29.4719,-95.0789],
["KHNX","San Joaquin Valley, CA",36.3142,-119.6311],
["KHPX","Fort Campbell, KY",36.7367,-87.285],
["KHTX","Huntsville, AL",34.9306,-86.0836],
["KICT","Wichita, KS",37.6544,-97.4425],
["KICX","Cedar City, UT",37.5908,-112.8622],
["KILN","Cincinnati, OH",39.4203,-83.8217],
["KILX","Lincoln, IL",40.1506,-89.3367],
["KIND","Indianapolis, IN",39.7075,-86.2803],
["KINX","Tulsa, OK",36.175,-95.5644],
["KIWA","Phoenix, AZ",33.2892,-111.6692],
["KIWX","Northern Indiana, IN",41.4086,-85.7],
["KJAX","Jacksonville, FL",30.4844,-81.7019],
["KJGX","Robins AFB, GA",32.675,-83.3511],
["KJKL","Jackson, KY",37.5908,-83.3131],
["KLBB","Lubbock, TX",33.6542,-101.8136],
["KLCH","Lake Charles, LA",30.125,-93.2158],
["KLGX","Langley Hill, WA",47.1158,-124.1069],
["KLNX","North Platte, NE",41.9578,-100.5758],
["KLOT","Chicago, IL",41.6044,-88.0847],
["KLRX","Elko, NV",40.7397,-116.8028],
["KLSX","St. Louis, MO",38.6989,-90.6828],
["KLTX","Wilmington, NC",33.9892,-78.4292],
["KLVX","Louisville, KY",37.9753,-85.9439],
["KLWX","Washington, DC",38.9763,-77.4875],
["KLZK","Little Rock, AR",34.8364,-92.2619],
["KMAF","Midland, TX",31.9433,-102.1889],
["KMAX","Medford, OR",42.0811,-122.7161],
["KMBX","Minot AFB, ND",48.3925,-100.8644],
["KMHX","Morehead City, NC",34.7758,-76.8764],
["KMKX","Milwaukee, WI",42.9678,-88.5506],
["KMLB","Melbourne, FL",28.1131,-80.6544],
["KMOB","Mobile, AL",30.6794,-88.2397],
["KMPX","Minneapolis, MN",44.8489,-93.5653],
["KMQT","Marquette, MI",46.5311,-87.5483],
["KMRX","Knoxville, TN",36.1683,-83.4019],
["KMSX","Missoula, MT",47.0411,-113.9861],
["KMTX","Salt Lake City, UT",41.2628,-112.4469],
["KMUX","San Francisco, CA",37.1553,-121.8975],
["KMVX","Fargo, ND",47.5281,-97.325],
["KMXX","Maxwell AFB, AL",32.5367,-85.7897],
["KNKX","San Diego, CA",32.9189,-117.0419],
["KNQA","Memphis, TN",35.3447,-89.8733],
["KOAX","Omaha, NE",41.3203,-96.3664],
["KOHX","Nashville, TN",36.2472,-86.5625],
["KOKX","New York City, NY",40.8656,-72.8644],
["KOTX","Spokane, WA",47.6806,-117.6258],
["KPAH","Paducah, KY",37.0683,-88.7719],
["KPBZ","Pittsburgh, PA",40.5317,-80.2183],
["KPDT","Pendleton, OR",45.6906,-118.8528],
["KPOE","Fort Johnson, LA",31.1553,-92.9758],
["KPUX","Pueblo, CO",38.4594,-104.1814],
["KRAX","Raleigh, NC",35.6653,-78.49],
["KRGX","Reno, NV",39.7542,-119.4611],
["KRIW","Riverton, WY",43.0661,-108.4767],
["KRLX","Charleston, WV",38.3119,-81.7239],
["KRTX","Portland, OR",45.715,-122.9642],
["KSFX","Pocatello, ID",43.1058,-112.6853],
["KSGF","Springfield, MO",37.2353,-93.4003],
["KSHV","Shreveport, LA",32.4506,-93.8411],
["KSJT","San Angelo, TX",31.3711,-100.4922],
["KSOX","Santa Ana, CA",33.8178,-117.635],
["KSRX","Fort Smith, AR",35.2906,-94.3617],
["KTBW","Tampa, FL",27.7053,-82.4019],
["KTFX","Great Falls, MT",47.4597,-111.3844],
["KTLH","Tallahassee, FL",30.3975,-84.3289],
["KTLX","Oklahoma City, OK",35.3331,-97.2775],
["KTWX","Topeka, KS",38.9969,-96.2325],
["KTYX","Montague, NY",43.7558,-75.68],
["KUDX","Rapid City, SD",44.125,-102.8294],
["KUEX","Hastings, NE",40.3208,-98.4417],
["KVAX","Moody AFB, GA",30.89,-83.0019],
["KVBX","Vandenberg SFB, CA",34.8381,-120.3958],
["KVNX","Vance AFB, OK",36.7408,-98.1275],
["KVTX","Los Angeles, CA",34.4117,-119.1786],
["KVWX","Evansville, IN",38.26,-87.7247],
["KYUX","Yuma, AZ",32.4953,-114.6558],
["PABC","Bethel, AK",60.7928,-161.8742],
["PACG","Sitka, AK",56.8528,-135.5292],
["PAEC","Nome, AK",64.5114,-165.295],
["PAHG","Anchorage, AK",60.7259,-151.3515],
["PAIH","Middleton Island, AK",59.4619,-146.3011],
["PAKC","King Salmon, AK",58.6794,-156.6294],
["PAPD","Fairbanks, AK",65.0356,-147.4992],
["PGUA","Guam, GU",13.4544,144.8083],
["PHKI","South Kauai, HI",21.8942,-159.5522],
["PHKM","Kohala, HI",20.1256,-155.7778],
["PHMO","Molokai, HI",21.1328,-157.18],
["PHWA","South Shore, HI",19.095,-155.5689],
["TJUA","San Juan, PR",18.1175,-66.0786]];
const $ = id => document.getElementById(id), Q = new URLSearchParams(location.search);

/* ---------- colours: [value, colour] stops; a pair of equal values makes a hard edge ---------- */
const REF = [[5, '#4a6fb5'], [15, '#6fb0dc'], [20, '#4fc46a'], [30, '#0f6e2c'], [35, '#cfe34a'], [35, '#f5ee50'], [45, '#f2a332'], [50, '#dd7320'], [50, '#ef3b26'], [60, '#7c0f0f'], [60, '#d98fb4'], [70, '#a8557e'], [70, '#c65ad6'], [80, '#6a1a9a'], [80, '#a6f0ee'], [95, '#ffffff']];
const VEL = [[-120, '#ff5fd0'], [-90, '#3a1a9e'], [-70, '#1f5fe0'], [-50, '#28d0e8'], [-35, '#7df0a0'], [-20, '#12c030'], [-4, '#0a4a14'], [0, '#6f7f70'], [4, '#5a1212'], [20, '#d01818'], [35, '#ff6a5a'], [50, '#ffb08a'], [70, '#ffe04a'], [90, '#a85a00'], [120, '#5a2a00']];
const CC = [[0.2, '#20204a'], [0.45, '#2a3fa8'], [0.65, '#3f7fe0'], [0.75, '#40c8c0'], [0.8, '#40c040'], [0.85, '#d8e040'], [0.9, '#f0a030'], [0.95, '#d83020'], [0.98, '#8a1030'], [1.0, '#c070b0'], [1.05, '#f0d8f0']];
const ZDR = [[-4, '#303030'], [-1, '#9a9a9a'], [0, '#e8e8e8'], [0.3, '#5a7fd0'], [1, '#2ac8d8'], [1.5, '#30c050'], [2.5, '#f0e840'], [3.5, '#f09030'], [5, '#d82020'], [6.5, '#e070d0'], [8, '#ffffff']];
const KDP = [[-2, '#505050'], [-0.5, '#a0a0a0'], [0, '#d0c0d0'], [0.5, '#7ab8e0'], [1, '#30c8b0'], [2, '#28a838'], [3, '#e8e840'], [4, '#f09828'], [5.5, '#d82020'], [7, '#d050c8'], [10, '#ffffff']];
const RAIN = [[0.01, '#9fd8f0'], [0.1, '#4a9fe0'], [0.25, '#2f60c8'], [0.5, '#40c050'], [1, '#0f7a28'], [1.5, '#f2e14a'], [2, '#f2a53a'], [3, '#e2401f'], [4, '#a01020'], [6, '#c040c0'], [10, '#f0d8ff']];
const TOPS = [[5, '#8090a0'], [15, '#5090e0'], [25, '#40c0b0'], [30, '#30b040'], [35, '#e8e040'], [45, '#f09030'], [50, '#d82820'], [60, '#c040c0'], [70, '#ffffff']];
const VIL = [[0.5, '#5a6f96'], [5, '#5aa8e8'], [10, '#2f62d0'], [15, '#38c060'], [25, '#0f7a2c'], [30, '#f5ee50'], [40, '#f2a332'], [50, '#ef3b26'], [60, '#8c0f1a'], [65, '#e070d0'], [80, '#ffffff']];
const HC = {10: ['Birds or bugs', '#9c9c9c'], 20: ['Ground clutter', '#5a5a5a'], 30: ['Ice crystals', '#f5b5d0'], 40: ['Dry snow', '#7fd8f0'], 50: ['Wet snow', '#3f7fd8'], 60: ['Rain', '#6fe06f'], 70: ['Heavy rain', '#148a28'], 80: ['Big drops', '#d8c060'], 90: ['Graupel', '#f08030'], 100: ['Hail with rain', '#e02020'], 110: ['Large hail', '#a01030'], 120: ['Giant hail', '#f0f050'], 140: ['Unknown', '#7030a0'], 150: ['Range folded', '#5a2a7a']};

/* six low tilts, with the older product names as a second choice */
const T = ['0.5°', '0.9°', '1.3°', '1.8°', '2.4°', '3.1°'], P6 = ['N0', 'NA', 'N1', 'NB', 'N2', 'N3'];
const six = (a, b) => P6.map(p => [p + a].concat(b ? [p + b] : []));
const PRODUCTS = {
  ref:  {name: 'Super-Res Reflectivity', short: 'Reflectivity', group: 'Standard', codes: six('B', 'Q'), stops: REF, unit: 'dBZ', ticks: [10, 20, 30, 40, 50, 60, 70, 80], help: 'Where rain, snow and hail are falling, and how hard.'},
  vel:  {name: 'Super-Res Velocity', short: 'Velocity', group: 'Standard', codes: six('G', 'U'), stops: VEL, unit: 'mph', k: 2.23694, ticks: [-100, -60, -30, 0, 30, 60, 100], help: 'Wind toward the radar is green, wind away is red.'},
  srv:  {name: 'Storm-Relative Velocity', short: 'Storm-Relative Velocity', group: 'Standard', codes: six('G', 'U'), stops: VEL, unit: 'mph', k: 2.23694, srv: true, ticks: [-100, -60, -30, 0, 30, 60, 100], help: 'Velocity with the storm’s own movement taken out, so rotation stands out. Set the storm movement below.'},
  cc:   {name: 'Correlation Coefficient', short: 'Correlation Coefficient', group: 'Dual-Polarization', codes: six('C'), stops: CC, unit: '', dec: 2, ticks: [0.3, 0.5, 0.7, 0.8, 0.9, 1], help: 'Low values inside a storm can mean debris, hail or mixed precipitation.'},
  zdr:  {name: 'Differential Reflectivity', short: 'Differential Reflectivity', group: 'Dual-Polarization', codes: six('X'), stops: ZDR, unit: 'dB', dec: 1, ticks: [-2, 0, 1, 2, 3, 4, 6], help: 'High for big raindrops, near zero for tumbling hail.'},
  kdp:  {name: 'Specific Differential Phase', short: 'Specific Differential Phase', group: 'Dual-Polarization', codes: six('K'), stops: KDP, unit: '°/km', dec: 1, ticks: [-1, 0, 1, 2, 3, 5, 7], help: 'Highlights the heaviest rain.'},
  hc:   {name: 'Precipitation Type by Tilt', short: 'Precipitation Type', group: 'Hydrometeor Classification', codes: six('H'), cat: HC, unit: '', help: 'The radar’s best guess at what is in the air.'},
  hhc:  {name: 'Hybrid Precipitation Type', short: 'Precipitation Type', group: 'Hydrometeor Classification', codes: [['HHC']], cat: HC, unit: '', help: 'Best guess at precipitation type closest to the ground.'},
  daa:  {name: '1-Hour Rainfall', short: '1-Hour Rainfall', group: 'Precipitation', codes: [['DAA']], stops: RAIN, unit: 'in', k: 0.01, dec: 2, ticks: [0.5, 2, 4, 6, 8], help: 'Radar estimate for the last hour.'},
  dta:  {name: 'Storm Total Rainfall', short: 'Storm Total Rainfall', group: 'Precipitation', codes: [['DTA']], stops: RAIN, unit: 'in', k: 0.01, dec: 2, ticks: [0.5, 2, 4, 6, 8], help: 'Radar estimate since the rain began.'},
  vil:  {name: 'Vertically Integrated Liquid (VIL)', short: 'VIL', group: 'Derived Products', codes: [['DVL']], stops: VIL, unit: 'kg/m²', dec: 0, ticks: [10, 20, 30, 40, 50, 60, 70], help: 'How much water and ice is stacked up in a storm. High numbers can mean large hail.'},
  eet:  {name: 'Echo Tops', short: 'Echo Tops', group: 'Derived Products', codes: [['EET']], stops: TOPS, unit: 'kft', dec: 0, ticks: [10, 20, 30, 40, 50, 60], help: 'How tall the storms are, in thousands of feet.'}
};

/* ---------- bzip2 ---------- */
function bunzip(src, pos) {
  let bit = 0, buf = 0; const out = []; let total = 0;
  const bits = n => { let r = 0; while (n > 0) { if (!bit) { if (pos >= src.length) throw new Error('short file'); buf = src[pos++]; bit = 8; } const t = Math.min(n, bit); r = r * (1 << t) + ((buf >> (bit - t)) & ((1 << t) - 1)); bit -= t; n -= t; } return r; };
  if (bits(24) !== 0x425a68) throw new Error('not bzip2');
  const max = (bits(8) - 48) * 100000;
  for (;;) {
    const a = bits(24), b = bits(24); if (a === 0x177245 && b === 0x385090) break; if (a !== 0x314159 || b !== 0x265359) throw new Error('bad block');
    bits(32); bits(1); const orig = bits(24), used = bits(16), sym = [];
    for (let i = 0; i < 16; i++) if (used & (0x8000 >> i)) { const m = bits(16); for (let j = 0; j < 16; j++) if (m & (0x8000 >> j)) sym.push(i * 16 + j); }
    const nT = bits(3), nS = bits(15), mtf = []; for (let i = 0; i < nT; i++) mtf.push(i);
    const sel = new Uint8Array(nS); for (let i = 0; i < nS; i++) { let j = 0; while (bits(1)) j++; const v = mtf.splice(j, 1)[0]; mtf.unshift(v); sel[i] = v; }
    const nSym = sym.length + 2, tabs = [];
    for (let t = 0; t < nT; t++) {
      const len = []; let l = bits(5); for (let i = 0; i < nSym; i++) { while (bits(1)) l += bits(1) ? -1 : 1; len.push(l); }
      const mn = Math.min(...len), mx = Math.max(...len), perm = [], limit = [], base = []; let code = 0, idx = 0;
      for (let L = mn; L <= mx; L++) { let c = 0; for (let i = 0; i < nSym; i++) if (len[i] === L) { perm.push(i); c++; } base[L] = idx - code; code += c; idx += c; limit[L] = code - 1; code <<= 1; }
      tabs.push({mn, mx, perm, limit, base});
    }
    const tt = new Uint32Array(max), cnt = new Uint32Array(256), list = sym.slice(); let n = 0, g = 0, left = 0, tb = null, run = 0, rb = 1;
    for (;;) {
      if (!left) { tb = tabs[sel[g++]]; left = 50; } left--;
      let L = tb.mn, c = bits(L); while (L <= tb.mx && c > tb.limit[L]) { c = c * 2 + bits(1); L++; } if (L > tb.mx) throw new Error('bad code');
      const s = tb.perm[c + tb.base[L]];
      if (s < 2) { run += rb << s; rb <<= 1; continue; }
      if (run) { const v = list[0]; cnt[v] += run; while (run--) tt[n++] = v; run = 0; rb = 1; }
      if (s === nSym - 1) break;
      const v = list[s - 1]; for (let k = s - 1; k > 0; k--) list[k] = list[k - 1]; list[0] = v; cnt[v]++; tt[n++] = v;
    }
    let sum = 0; const start = new Uint32Array(256); for (let i = 0; i < 256; i++) { start[i] = sum; sum += cnt[i]; }
    for (let i = 0; i < n; i++) { const v = tt[i] & 255; tt[start[v]++] |= i << 8; }
    let chunk = new Uint8Array(Math.max(n * 2, 65536)), o = 0, p = tt[orig] >>> 8, prev = -1, reps = 0;
    for (let i = 0; i < n; i++) { const e = tt[p], v = e & 255; p = e >>> 8;
      const need = reps === 4 ? v : 1; if (o + need > chunk.length) { const c2 = new Uint8Array(chunk.length * 2 + need); c2.set(chunk); chunk = c2; }
      if (reps === 4) { for (let r = 0; r < v; r++) chunk[o++] = prev; reps = 0; prev = -1; continue; }
      chunk[o++] = v; if (v === prev) reps++; else { prev = v; reps = 1; } }
    out.push(chunk.subarray(0, o)); total += o;
  }
  const all = new Uint8Array(total); let q = 0; for (const c of out) { all.set(c, q); q += c.length; } return all;
}

/* ---------- NEXRAD Level III file -> a grid of raw levels, 720 half-degree spokes ---------- */
const GATE = {94: 1, 99: 0.25, 134: 1, 135: 1};       // km between gates; everything else used here is 0.25
const half = v => { const e = v >> 10 & 31, f = v & 1023; return (v >> 15 ? -1 : 1) * (e ? Math.pow(2, e - 16) * (1 + f / 1024) : f / 512); };   // the radar's own 16-bit number format
function decode(ab) {
  const b = new Uint8Array(ab), dv = new DataView(ab); let o = -1;
  for (let i = 0; i < 90 && i + 120 < b.length; i++) { const c = dv.getInt16(i); if (c > 15 && c < 300 && dv.getInt16(i + 18) === -1 && Math.abs(dv.getInt32(i + 20)) < 90000 && Math.abs(dv.getInt32(i + 24)) <= 180000) { o = i; break; } }
  if (o < 0) throw new Error('not a radar file');
  const hw = n => dv.getInt16(o + 2 * (n - 1)), f32 = n => dv.getFloat32(o + 2 * (n - 1));
  const code = dv.getInt16(o), r = {code, lat: dv.getInt32(o + 20) / 1000, lon: dv.getInt32(o + 24) / 1000, vcp: hw(18), elev: hw(30) / 10, gate: GATE[code] || 0.25};
  r.time = ((dv.getUint16(o + 40) - 1) * 86400 + dv.getInt32(o + 42)) * 1000;
  if ([94, 99, 153, 154, 155].includes(code)) { r.min = hw(31) / 10; r.inc = hw(32) / 10; }
  else if (code === 134) { const n = [31, 32, 33, 34, 35].map(q => hw(q) & 65535); r.vil = [half(n[0]), half(n[1]), n[2], half(n[3]), half(n[4])]; }   // part straight line, part log scale
  else if ([159, 161, 163, 170, 172].includes(code)) { r.scale = f32(31); r.offset = f32(33); }
  const so = dv.getInt32(o + 108) * 2 + o; let s = b.subarray(so); if (s[0] === 0x42 && s[1] === 0x5a) s = bunzip(b, so);
  const d = new DataView(s.buffer, s.byteOffset, s.byteLength); let p = 16;            // block header 10, layer header 6
  if (d.getUint16(p) !== 16) { r.empty = true; r.bins = 1; r.data = new Uint8Array(720); return r; }   // a text-only file: nothing to draw
  const nb = d.getUint16(p + 4), nr = d.getUint16(p + 12); p += 14; r.bins = nb; r.data = new Uint8Array(nb * 720); let any = 0;
  for (let i = 0; i < nr; i++) {
    const len = d.getUint16(p), a0 = d.getUint16(p + 2) / 10, da = d.getUint16(p + 4) / 10 || 0.5; p += 6; const row = s.subarray(p, p + nb); p += len;
    for (let k = Math.round(a0 * 2 - 0.001), e = Math.max(k + 1, Math.round((a0 + da) * 2 - 0.001)); k < e; k++) r.data.set(row, ((k % 720) + 720) % 720 * nb);
    if (!any) for (let j = 0; j < nb; j++) if (row[j] > 1) { any = 1; break; }
  }
  r.empty = !any; return r;
}
function valueOf(r, v, prod) { // raw level -> display value (null = nothing there)
  if (prod.cat) return prod.cat[v] ? v : null;
  if (r.vil) { const [ls, lo, at, gs, go] = r.vil; if (v < 2 || v > 254) return null; return v < at ? (v - lo) / ls : Math.exp((v - go) / gs); }
  if (r.code === 135) { const q = v & 127; return q < 2 ? null : q - 2; }
  if (r.scale !== undefined) { if (v < (r.code >= 170 ? 1 : 2)) return null; return (v - r.offset) / r.scale * (prod.k || 1); }
  if (v < 2) return null; return (r.min + (v - 2) * r.inc) * (prod.k || 1);
}
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
function colorAt(stops, v) { if (v < stops[0][0]) return null; for (let i = 1; i < stops.length; i++) if (v < stops[i][0]) { const [a, ca] = stops[i - 1], [z, cz] = stops[i], f = (v - a) / (z - a || 1), A = rgb(ca), Z = rgb(cz); return A.map((x, j) => Math.round(x + (Z[j] - x) * f)); } return rgb(stops[stops.length - 1][1]); }
function palette(r, prod) {
  const p = new Uint8Array(1024), vel = prod.stops === VEL;
  for (let v = 0; v < 256; v++) { let c = null; const x = valueOf(r, v, prod); if (x !== null) c = prod.cat ? rgb(prod.cat[x][1]) : colorAt(prod.stops, vel ? Math.max(-120, x) : x); else if (vel && v === 1) c = [90, 42, 122]; if (c) p.set([c[0], c[1], c[2], 255], v * 4); }
  return p;
}

/* ---------- map ---------- */
const saved = (() => { try { return JSON.parse(localStorage.getItem('fw-radar') || '{}') || {}; } catch (e) { return {}; } })();
const pick = (k, ok, d) => { const a = Q.get(k); if (a !== null && ok(a)) return a; return ok(saved[k]) ? saved[k] : d; };
const S = {
  site: String(pick('site', v => SITES.some(s => s[0] === String(v).toUpperCase()), 'KLSX')).toUpperCase(), product: pick('product', v => Object.prototype.hasOwnProperty.call(PRODUCTS, v), 'ref'), tilt: +pick('tilt', v => /^[0-5]$/.test(String(v)), 0),
  frames: 8, base: ['dark', 'sat'].includes(saved.base) ? saved.base : 'dark', warn: saved.warn !== false, county: saved.county !== false, follow: saved.follow !== false, opacity: saved.opacity >= 0.2 && saved.opacity <= 1 ? saved.opacity : 0.85, dir: saved.dir >= 0 && saved.dir <= 360 ? saved.dir : 240, spd: saved.spd >= 0 && saved.spd <= 100 ? saved.spd : 35,
  list: [], at: 0, play: false
};
const keep = () => { if (Q.has('mini')) return; /* the homepage box never changes a visitor's saved radar settings */ try { localStorage.setItem('fw-radar', JSON.stringify({site: S.site, product: S.product, tilt: S.tilt, base: S.base, warn: S.warn, county: S.county, follow: S.follow, opacity: S.opacity, dir: S.dir, spd: S.spd})); } catch (e) {} };
const siteOf = id => SITES.find(s => s[0] === id);
const s0 = siteOf(S.site), map = L.map('rmap', {zoomControl: false, preferCanvas: true, center: [s0[2], s0[3]], zoom: innerWidth < 700 ? 7 : 8, minZoom: 4, maxZoom: 14, zoomSnap: 0.5});
L.control.zoom({position: 'topright'}).addTo(map); map.attributionControl.setPrefix('');
for (const [n, z] of [['radar', 300], ['lines', 350], ['warn', 420], ['names', 450], ['sites', 460]]) map.createPane(n).style.zIndex = z;
for (const n of ['radar', 'lines', 'names']) map.getPane(n).style.pointerEvents = 'none';
const BASE = {dark: L.layerGroup([], {attribution: 'Map lines: U.S. Census Bureau'}), sat: L.tileLayer('https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}', {crossOrigin: 'anonymous', attribution: 'Imagery: USGS', maxNativeZoom: 16, maxZoom: 18})};
function setBase() { for (const k in BASE) if (k === S.base) BASE[k].addTo(map); else map.removeLayer(BASE[k]); }

/* city names, drawn here so the map needs no outside labels. 1 = biggest, 4 = only when zoomed in */
const CITIES = [["St. Louis",38.627,-90.199,1],["Kansas City",39.1,-94.578,1],["Chicago",41.878,-87.63,1],["Springfield",37.209,-93.292,2],["Columbia",38.952,-92.334,2],["Springfield",39.782,-89.65,2],["Peoria",40.694,-89.589,2],["Cape Girardeau",37.306,-89.518,2],["Paducah",37.083,-88.6,2],["Evansville",37.972,-87.571,2],["Quincy",39.936,-91.41,3],["Rolla",37.951,-91.771,3],["Effingham",39.12,-88.543,3],["Jefferson City",38.577,-92.174,3],["Farmington",37.781,-90.422,3],["Mount Vernon",38.317,-88.903,3],["Carbondale",37.727,-89.217,3],["Hannibal",39.708,-91.358,3],["Poplar Bluff",36.757,-90.393,3],["West Plains",36.728,-91.852,3],["Kirksville",40.195,-92.583,3],["Sedalia",38.704,-93.228,3],["Joplin",37.084,-94.513,2],["St. Joseph",39.768,-94.847,3],["Sikeston",36.877,-89.588,3],["Champaign",40.116,-88.243,3],["Decatur",39.84,-88.955,3],["Bloomington",40.484,-88.994,3],["Jacksonville",39.734,-90.229,3],["Vandalia",38.961,-89.094,3],["Litchfield",39.175,-89.654,4],["Alton",38.891,-90.184,4],["Belleville",38.52,-89.984,4],["St. Charles",38.784,-90.481,4],["Festus",38.221,-90.396,4],["Washington",38.558,-91.012,4],["Troy",38.979,-90.981,4],["Union",38.45,-91.008,4],["Sullivan",38.208,-91.16,4],["Potosi",37.936,-90.788,4],["Perryville",37.724,-89.861,4],["Ste. Genevieve",37.981,-90.042,4],["Chester",37.914,-89.822,4],["Sparta",38.123,-89.702,4],["Centralia",38.525,-89.133,3],["Salem",38.627,-88.946,4],["Greenville",38.892,-89.413,4],["Edwardsville",38.811,-89.953,4],["Jerseyville",39.12,-90.328,4],["Bowling Green",39.342,-91.195,4],["Warrenton",38.811,-91.141,4],["Hermann",38.704,-91.437,4],["Mexico",39.17,-91.883,4],["Moberly",39.418,-92.438,3],["Fulton",38.847,-91.948,4],["Cuba",38.063,-91.404,4],["Salem",37.645,-91.536,4],["Ironton",37.597,-90.627,4],["Fredericktown",37.56,-90.294,4],["Du Quoin",38.012,-89.236,4],["Marion",37.731,-88.933,4],["Pinckneyville",38.08,-89.382,4],["Nashville",38.344,-89.381,4],["Highland",38.74,-89.671,4],["Waterloo",38.336,-90.15,4],["Red Bud",38.212,-89.994,4],["O'Fallon",38.81,-90.7,4],["Minneapolis",44.978,-93.265,1],["Des Moines",41.587,-93.625,2],["Omaha",41.257,-95.935,2],["Quad Cities",41.524,-90.578,2],["Cedar Rapids",41.978,-91.666,3],["Milwaukee",43.039,-87.907,2],["Madison",43.073,-89.401,3],["Indianapolis",39.768,-86.158,1],["Terre Haute",39.467,-87.414,3],["Louisville",38.253,-85.759,2],["Lexington",38.041,-84.504,3],["Nashville",36.163,-86.782,1],["Memphis",35.15,-90.049,1],["Knoxville",35.961,-83.921,2],["Chattanooga",35.046,-85.309,3],["Jonesboro",35.842,-90.704,3],["Little Rock",34.746,-92.29,2],["Fayetteville",36.063,-94.157,3],["Fort Smith",35.386,-94.398,3],["Tulsa",36.154,-95.993,2],["Oklahoma City",35.468,-97.516,1],["Wichita",37.687,-97.33,2],["Topeka",39.047,-95.675,3],["Dodge City",37.753,-100.017,3],["Goodland",39.351,-101.71,3],["Dallas",32.777,-96.797,1],["Houston",29.76,-95.37,1],["San Antonio",29.424,-98.494,1],["Austin",30.267,-97.743,2],["El Paso",31.762,-106.485,1],["Lubbock",33.578,-101.855,2],["Amarillo",35.222,-101.831,2],["Midland",31.997,-102.078,3],["Corpus Christi",27.801,-97.396,2],["Brownsville",25.902,-97.497,3],["Shreveport",32.525,-93.75,2],["New Orleans",29.951,-90.072,1],["Baton Rouge",30.451,-91.187,3],["Jackson",32.299,-90.185,2],["Mobile",30.695,-88.04,2],["Birmingham",33.519,-86.81,2],["Montgomery",32.367,-86.3,3],["Huntsville",34.73,-86.586,3],["Atlanta",33.749,-84.388,1],["Savannah",32.081,-81.091,2],["Tallahassee",30.438,-84.281,2],["Jacksonville",30.332,-81.656,2],["Orlando",28.538,-81.379,2],["Tampa",27.951,-82.457,1],["Miami",25.762,-80.192,1],["Key West",24.555,-81.78,3],["Charleston",32.777,-79.931,2],["Columbia",34.001,-81.035,2],["Charlotte",35.227,-80.843,1],["Raleigh",35.78,-78.638,2],["Wilmington",34.226,-77.945,3],["Norfolk",36.851,-76.286,2],["Richmond",37.541,-77.436,2],["Roanoke",37.271,-79.941,3],["Charleston",38.35,-81.633,2],["Washington",38.907,-77.037,1],["Baltimore",39.29,-76.612,2],["Philadelphia",39.953,-75.165,1],["Pittsburgh",40.441,-79.996,1],["New York",40.713,-74.006,1],["Albany",42.653,-73.757,2],["Buffalo",42.886,-78.878,2],["Syracuse",43.048,-76.147,3],["Boston",42.36,-71.059,1],["Burlington",44.476,-73.212,2],["Portland",43.659,-70.257,2],["Bangor",44.801,-68.778,3],["Cleveland",41.499,-81.694,1],["Columbus",39.961,-82.999,2],["Cincinnati",39.103,-84.512,1],["Detroit",42.331,-83.046,1],["Grand Rapids",42.963,-85.668,2],["Marquette",46.544,-87.396,3],["Green Bay",44.513,-88.013,2],["Duluth",46.787,-92.1,2],["Fargo",46.877,-96.79,2],["Bismarck",46.808,-100.784,2],["Minot",48.233,-101.296,3],["Sioux Falls",43.545,-96.731,2],["Rapid City",44.081,-103.231,2],["Aberdeen",45.465,-98.486,3],["North Platte",41.124,-100.765,3],["Lincoln",40.813,-96.703,3],["Denver",39.739,-104.99,1],["Grand Junction",39.064,-108.551,2],["Pueblo",38.254,-104.609,3],["Cheyenne",41.14,-104.82,2],["Casper",42.85,-106.325,3],["Billings",45.783,-108.501,1],["Great Falls",47.506,-111.3,2],["Missoula",46.872,-113.994,3],["Boise",43.615,-116.202,1],["Salt Lake City",40.761,-111.891,1],["Las Vegas",36.17,-115.14,1],["Reno",39.53,-119.814,2],["Phoenix",33.448,-112.074,1],["Tucson",32.222,-110.975,2],["Flagstaff",35.198,-111.651,2],["Albuquerque",35.084,-106.65,1],["Los Angeles",34.052,-118.244,1],["San Diego",32.716,-117.161,2],["Fresno",36.738,-119.787,2],["Sacramento",38.582,-121.494,2],["San Francisco",37.775,-122.419,1],["Eureka",40.802,-124.164,3],["Medford",42.327,-122.876,3],["Portland",45.515,-122.678,1],["Seattle",47.606,-122.332,1],["Spokane",47.659,-117.426,2],["Anchorage",61.218,-149.9,1],["Fairbanks",64.838,-147.716,2],["Honolulu",21.307,-157.858,1],["Hilo",19.707,-155.085,2],["San Juan",18.466,-66.106,1]];
function paintNames(x, sz) {
  const z = map.getZoom(), lim = z < 6 ? 1 : z < 7.5 ? 2 : z < 8.8 ? 3 : 4, used = []; x.font = '600 13px Barlow,Arial'; x.lineJoin = 'round'; x.textBaseline = 'middle'; x.textAlign = 'left';
  for (const [n, la, lo, t] of CITIES) { if (t > lim) continue; const p = map.latLngToContainerPoint([la, lo]); if (p.x < 4 || p.y < 8 || p.x > sz.x - 10 || p.y > sz.y - 8) continue; const w = x.measureText(n).width, b = [p.x - 4, p.y - 9, p.x + w + 12, p.y + 9]; if (used.some(u => b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1])) continue; used.push(b);
    x.beginPath(); x.arc(p.x, p.y, 2.2, 0, 7); x.fillStyle = '#fff'; x.fill(); x.strokeStyle = 'rgba(0,0,0,.85)'; x.lineWidth = 3.5; x.strokeText(n, p.x + 6, p.y); x.fillText(n, p.x + 6, p.y); }
}
const Names = L.Layer.extend({
  onAdd() { this._c = L.DomUtil.create('canvas', 'leaflet-zoom-hide', map.getPane('names')); map.on('move resize zoomend viewreset', this.draw, this); this.draw(); if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => this.draw()); },
  draw() { const c = this._c, sz = map.getSize(), k = Math.min(2, devicePixelRatio || 1); c.width = sz.x * k; c.height = sz.y * k; c.style.width = sz.x + 'px'; c.style.height = sz.y + 'px'; L.DomUtil.setPosition(c, map.containerPointToLayerPoint([0, 0])); const x = c.getContext('2d'); x.scale(k, k); paintNames(x, sz); }
});

/* the radar picture: a mesh around the site so the polar grid lands exactly on the map */
const RAD = Math.PI / 180, RE = 6371;
const Radar = L.Layer.extend({
  onAdd() {
    const c = this._c = L.DomUtil.create('canvas', 'leaflet-zoom-animated', map.getPane('radar')); c.id = 'rcanvas';
    const gl = this.gl = Q.get('gl') === '0' ? null : c.getContext('webgl', {premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false}); if (!gl) this.x = c.getContext('2d');
    else { this._init(); c.addEventListener('webglcontextlost', e => e.preventDefault()); c.addEventListener('webglcontextrestored', () => { this._init(); S.list.forEach(f => { f.tex = f.pal = null; }); this.draw(); }); }
    map.on('move resize zoomend viewreset', this.draw, this); map.on('zoomanim', this._anim, this); this.draw();
  },
  _init() {
    const gl = this.gl, sh = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(x)); return x; };
    const p = this.p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, 'attribute vec2 pos;attribute vec2 km;varying highp vec2 v;void main(){v=km;gl_Position=vec4(pos,0.,1.);}'));
    gl.attachShader(p, sh(gl.FRAGMENT_SHADER, 'precision highp float;varying highp vec2 v;uniform sampler2D d,c;uniform float bins,gate,shift,ang,op;void main(){float r=length(v)/gate;if(r>=bins)discard;float a=atan(v.x,v.y);float t=fract(a/6.28318530718+1.);float i=floor(texture2D(d,vec2((floor(r)+.5)/bins,t)).r*255.+.5);if(i<.5)discard;if(shift!=0.&&i>1.5)i=clamp(floor(i-shift*cos(a-ang)+.5),2.,255.);vec4 q=texture2D(c,vec2((i+.5)/256.,.5));if(q.a<.5)discard;gl_FragColor=vec4(q.rgb,op);}'));
    gl.linkProgram(p); gl.useProgram(p); this.u = {}; for (const n of ['d', 'c', 'bins', 'gate', 'shift', 'ang', 'op']) this.u[n] = gl.getUniformLocation(p, n);
    this.pb = gl.createBuffer(); this.kb = gl.createBuffer(); this.ib = gl.createBuffer(); this.N = 48; const N = this.N, ix = [];
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const a = y * (N + 1) + x; ix.push(a, a + 1, a + N + 1, a + 1, a + N + 2, a + N + 1); }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(ix), gl.STATIC_DRAW); this.meshKey = '';
  },
  _mesh(f) { // map points for a square of ground distances around the radar
    const half = f.bins * f.gate, key = f.lat + ',' + f.lon + ',' + half; if (key === this.meshKey) return; this.meshKey = key; const N = this.N, km = [], ll = [], p1 = f.lat * RAD;
    for (let y = 0; y <= N; y++) for (let x = 0; x <= N; x++) { const X = (x / N * 2 - 1) * half, Y = (1 - y / N * 2) * half, d = Math.hypot(X, Y) / RE, t = Math.atan2(X, Y), p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(t)), l2 = f.lon * RAD + Math.atan2(Math.sin(t) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2)); km.push(X, Y); ll.push([p2 / RAD, l2 / RAD]); }
    this.ll = ll; const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.kb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(km), gl.STATIC_DRAW);
  },
  _tex(fmt, w, h, data) { const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.texImage2D(gl.TEXTURE_2D, 0, fmt, w, h, 0, fmt, gl.UNSIGNED_BYTE, data); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return t; },
  free(f) { if (this.gl && f.tex) { this.gl.deleteTexture(f.tex); this.gl.deleteTexture(f.pal); f.tex = f.pal = null; } },
  _anim(e) { const s = map.getZoomScale(e.zoom, this._z), o = map._latLngBoundsToNewLayerBounds(this._b, e.zoom, e.center).min; L.DomUtil.setTransform(this._c, o, s); },
  _plain(w, h, sz) { // same picture worked out dot by dot, for browsers without WebGL
    const x = this.x, f = S.list[S.at], prod = PRODUCTS[S.product]; x.clearRect(0, 0, w, h); if (!f) return; if (!f.pal2) f.pal2 = palette(f, prod);
    const im = x.createImageData(w, h), o = new Uint32Array(im.data.buffer), P = new Uint32Array(256), a = Math.round(S.opacity * 255); for (let i = 0; i < 256; i++) if (f.pal2[i * 4 + 3]) P[i] = (a << 24 | f.pal2[i * 4 + 2] << 16 | f.pal2[i * 4 + 1] << 8 | f.pal2[i * 4]) >>> 0;
    const p1 = f.lat * RAD, s1 = Math.sin(p1), c1 = Math.cos(p1), dl = new Float64Array(w), sh = prod.srv && f.inc ? S.spd * 0.44704 / f.inc : 0, ang = (S.dir + 180) * RAD, reach = f.bins * f.gate; for (let i = 0; i < w; i++) dl[i] = (map.containerPointToLatLng([(i + 0.5) / w * sz.x, 0]).lng - f.lon) * RAD;
    const sd = dl.map(Math.sin), cd = dl.map(Math.cos);
    for (let j = 0; j < h; j++) { const p2 = map.containerPointToLatLng([0, (j + 0.5) / h * sz.y]).lat * RAD, s2 = Math.sin(p2), c2 = Math.cos(p2); if (Math.abs(p2 - p1) * RE > reach) continue;
      for (let i = 0; i < w; i++) { const X = sd[i] * c2, Y = c1 * s2 - s1 * c2 * cd[i], km = Math.atan2(Math.sqrt(X * X + Y * Y), s1 * s2 + c1 * c2 * cd[i]) * RE; if (km >= reach) continue; let az = Math.atan2(X, Y); if (az < 0) az += 2 * Math.PI;
        let v = f.data[(az / RAD * 2 | 0) % 720 * f.bins + (km / f.gate | 0)]; if (!v) continue; if (sh && v > 1) v = Math.max(2, Math.min(255, Math.floor(v - sh * Math.cos(az - ang) + 0.5))); o[j * w + i] = P[v]; } }
    x.putImageData(im, 0, 0);
  },
  draw() {
    const gl = this.gl; if (gl && gl.isContextLost() || !gl && !this.x) return; const c = this._c, sz = map.getSize(), dpr = gl ? Math.min(2, devicePixelRatio || 1) : sz.x * sz.y > 5e5 ? 0.6 : 1, w = Math.round(sz.x * dpr), h = Math.round(sz.y * dpr);
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; c.style.width = sz.x + 'px'; c.style.height = sz.y + 'px'; }
    L.DomUtil.setPosition(c, map.containerPointToLayerPoint([0, 0])); this._z = map.getZoom(); this._b = map.getBounds(); if (!gl) return this._plain(w, h, sz); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    const f = S.list[S.at]; if (!f) return; const prod = PRODUCTS[S.product]; this._mesh(f);
    if (!f.tex) { f.tex = this._tex(gl.LUMINANCE, f.bins, 720, f.data); f.pal = this._tex(gl.RGBA, 256, 1, palette(f, prod)); }
    const pos = new Float32Array(this.ll.length * 2); this.ll.forEach((q, i) => { const p = map.latLngToContainerPoint(q); pos[i * 2] = p.x / sz.x * 2 - 1; pos[i * 2 + 1] = 1 - p.y / sz.y * 2; });
    const at = (n, b) => { const l = gl.getAttribLocation(this.p, n); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 2, gl.FLOAT, false, 0, 0); };
    gl.bindBuffer(gl.ARRAY_BUFFER, this.pb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.DYNAMIC_DRAW); at('pos', this.pb); at('km', this.kb); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ib);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, f.tex); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, f.pal);
    const u = this.u; gl.uniform1i(u.d, 0); gl.uniform1i(u.c, 1); gl.uniform1f(u.bins, f.bins); gl.uniform1f(u.gate, f.gate); gl.uniform1f(u.op, S.opacity); gl.uniform1f(u.shift, prod.srv && f.inc ? S.spd * 0.44704 / f.inc : 0); gl.uniform1f(u.ang, (S.dir + 180) * RAD);
    gl.drawElements(gl.TRIANGLES, this.N * this.N * 6, gl.UNSIGNED_SHORT, 0);
  }
});
const radar = new Radar();

/* ---------- loading ---------- */
let token = 0, tapped = null;
const reading = () => { if (tapped) { tapped.remove(); tapped = null; } };   // a tapped value belongs to one picture: clear it when the picture changes
const say = t => { $('rmsg').textContent = t || ''; $('rmsg').hidden = !t; };
const stamp = t => { const d = new Date(t), p = n => String(n).padStart(2, '0'); return `${d.getUTCFullYear()}_${p(d.getUTCMonth() + 1)}_${p(d.getUTCDate())}_${p(d.getUTCHours())}_${p(d.getUTCMinutes())}_00`; };
const keyTime = k => { const m = k.match(/(\d{4})_(\d\d)_(\d\d)_(\d\d)_(\d\d)_(\d\d)$/); return m ? Date.UTC(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]) : 0; };
async function listing(codes, hours) {
  for (const c of codes) { const pre = S.site.slice(1) + '_' + c + '_'; const r = await fetch(BUCKET + '?list-type=2&prefix=' + pre + '&start-after=' + pre + stamp(Date.now() - hours * 36e5)); if (!r.ok) throw new Error('list'); const x = new DOMParser().parseFromString(await r.text(), 'text/xml'), k = [...x.getElementsByTagName('Key')].map(e => e.textContent); if (k.length) return k.sort(); }
  return [];
}
async function load(quiet) {
  const me = ++token, prod = PRODUCTS[S.product]; if (S.tilt >= prod.codes.length) S.tilt = 0; ui(); keep(); if (!quiet) reading();
  if (!quiet) { S.list.forEach(f => radar.free(f)); S.list = []; S.at = 0; radar.draw(); clock(); say('Loading ' + prod.short.toLowerCase() + ' from ' + siteOf(S.site)[1] + '…'); }
  try {
    const keys = (await listing(prod.codes[S.tilt], 2)).slice(-S.frames); if (me !== token) return;
    if (!keys.length && auto && !quiet) { if (S.tilt) { S.tilt = 0; load(); return; } down.set(S.site, Date.now()); if (follow()) return; }   // picked for them and it has nothing: try the next closest
    if (!keys.length) { if (!quiet || !S.list.length) say(prod.codes.length > 1 && S.tilt ? 'This radar isn’t scanning that tilt right now. Try 0.5°.' : 'No new pictures from ' + siteOf(S.site)[1] + ' in the last 2 hours. It may be down for service, so try a nearby radar.'); return; }
    const have = new Map(S.list.map(f => [f.key, f])), wasLast = S.at >= S.list.length - 1, got = keys.map(k => have.get(k));
    const show = first => { if (me !== token) return; const cur = S.list[S.at], next = got.filter(Boolean); S.list = next; S.at = first || wasLast && !S.play || !cur ? Math.max(0, next.length - 1) : Math.max(0, next.indexOf(cur)); clock(); radar.draw(); };
    for (let i = keys.length - 1; i >= 0; i--) { if (got[i]) continue; // newest first, so there is something to look at right away
      try { const r = await fetch(BUCKET + keys[i]); if (!r.ok) throw new Error('file'); const f = decode(await r.arrayBuffer()); if (me !== token) return; f.key = keys[i]; f.t = keyTime(keys[i]) || f.time; got[i] = f; } catch (e) { continue; }
      say(''); show(!quiet && got.filter(Boolean).length === 1); }
    if (me !== token) return; for (const [k, f] of have) if (!keys.includes(k)) radar.free(f); show(false);
    if (!S.list.length) say('The newest picture didn’t load. Trying again in a minute.'); else if (S.list[S.list.length - 1].empty) say('Nothing on this product right now.'); else say('');
  } catch (e) { if (me === token && (!quiet || !S.list.length)) say('Couldn’t reach the National Weather Service radar feed. Check your connection; this will try again.'); }
}
function clock() {
  const f = S.list[S.at], n = S.list.length; $('rtime').textContent = f ? new Date(f.t).toLocaleString('en-US', {weekday: 'short', hour: 'numeric', minute: '2-digit', timeZoneName: 'short'}) : '--';
  const age = f ? Math.max(0, Math.round((Date.now() - S.list[n - 1].t) / 6e4)) : 0; $('rage').textContent = f ? (S.at === n - 1 ? (age < 1 ? 'just now' : age + ' min ago') : 'frame ' + (S.at + 1) + ' of ' + n) : ''; $('rage').classList.toggle('old', age > 20);
  const r = $('rscrub'); r.max = Math.max(0, n - 1); r.value = S.at; r.disabled = n < 2;
}
function step(d) { if (!S.list.length) return; reading(); S.at = (S.at + d + S.list.length) % S.list.length; clock(); radar.draw(); }
let timer = 0; function play(on) { S.play = on; clearTimeout(timer); $('rplay').textContent = on ? '❚❚' : '▶'; $('rplay').setAttribute('aria-label', on ? 'Pause loop' : 'Play loop'); if (on) { const go = () => { step(1); timer = setTimeout(go, S.at === S.list.length - 1 ? 1300 : 350); }; go(); } }

/* ---------- controls ---------- */
function legend() {
  const p = PRODUCTS[S.product], el = $('rlegend'); el.classList.toggle('cat', !!p.cat);
  if (p.cat) { el.innerHTML = Object.values(p.cat).map(c => `<span><i style="background:${c[1]}"></i>${c[0]}</span>`).join(''); return; }
  const lo = p.stops[0][0], hi = p.stops[p.stops.length - 1][0], pc = v => (v - lo) / (hi - lo) * 100;
  el.innerHTML = `<div class="bar" style="background:linear-gradient(to top,${p.stops.map(s => s[1] + ' ' + pc(s[0]).toFixed(1) + '%').join(',')})">${p.ticks.map(t => `<b style="bottom:${pc(t).toFixed(1)}%">${t}</b>`).join('')}</div><em>${p.unit}</em>`;
}
function ui() {
  const p = PRODUCTS[S.product]; $('rsite').value = S.site; $('rname').textContent = p.short; $('rwhere').textContent = S.site + ' · ' + siteOf(S.site)[1] + (p.codes.length > 1 ? ' · ' + T[S.tilt] : ''); $('rhelp').textContent = p.help;
  document.querySelectorAll('#rprods button').forEach(b => b.setAttribute('aria-pressed', b.dataset.p === S.product)); document.querySelectorAll('#rfast button').forEach(b => b.setAttribute('aria-pressed', b.dataset.p === S.product)); document.querySelectorAll('#rtilts button').forEach(b => { b.setAttribute('aria-pressed', +b.dataset.t === S.tilt); b.disabled = +b.dataset.t >= p.codes.length; });
  document.querySelectorAll('#rquick button').forEach(b => b.setAttribute('aria-pressed', b.dataset.s === S.site)); $('rmotion').hidden = !p.srv; $('rdirv').textContent = S.dir + '°'; $('rspdv').textContent = S.spd + ' mph'; legend();
}
$('rsite').innerHTML = SITES.slice().sort((a, b) => a[1].slice(-2).localeCompare(b[1].slice(-2)) || a[1].localeCompare(b[1])).map(s => `<option value="${s[0]}">${s[1]} (${s[0]})</option>`).join('');
$('rquick').innerHTML = [['KLSX', 'St. Louis'], ['KPAH', 'Paducah'], ['KSGF', 'Springfield'], ['KILX', 'Lincoln'], ['KEAX', 'Kansas City'], ['KVWX', 'Evansville']].map(q => `<button type="button" data-s="${q[0]}">${q[1]}</button>`).join('');
$('rtilts').innerHTML = T.map((t, i) => `<button type="button" data-t="${i}">${t}</button>`).join('');
{ let g = ''; $('rprods').innerHTML = Object.entries(PRODUCTS).map(([k, p]) => (p.group !== g ? `<h3>${g = p.group}</h3>` : '') + `<button type="button" data-p="${k}">${p.name}</button>`).join(''); }
/* moving the map changes the radar to the closest one that is working, so an area never looks clear just because it is out of range */
let auto = false, held = false, wait = 0; const down = new Map();
function follow() {
  if (!S.follow || held || map.getZoom() < 6) return false; const c = map.getCenter(), far = s => c.distanceTo([s[2], s[3]]) / 1000, bad = id => Date.now() - (down.get(id) || 0) < 6e5;
  const best = SITES.filter(s => !bad(s[0])).map(s => [far(s), s[0]]).sort((a, b) => a[0] - b[0])[0], now = far(siteOf(S.site));
  if (!best || best[1] === S.site || best[0] > 460) return false; if (!bad(S.site) && now - best[0] < 50) return false;   // stay put unless the other one is clearly closer
  auto = true; go(best[1], false, true); return true;
}
map.on('dragstart', () => { held = false; }); map.on('moveend', () => { clearTimeout(wait); wait = setTimeout(follow, 450); });
function go(id, move, self) { if (!self) { auto = false; held = move === false; down.delete(id); } S.site = id; const s = siteOf(id); if (move !== false) map.setView([s[2], s[3]], Math.max(map.getZoom(), innerWidth < 700 ? 7 : 7.5)); dots(); lines(); load(); }
$('rsite').onchange = e => go(e.target.value); $('rquick').onclick = e => { const b = e.target.closest('button'); if (b) go(b.dataset.s); };
$('rtilts').onclick = e => { const b = e.target.closest('button'); if (b) { S.tilt = +b.dataset.t; load(); } };
const panel = on => { $('radarApp').classList.toggle('open', on); $('rmenu').setAttribute('aria-expanded', on); };
$('rprods').onclick = e => { const b = e.target.closest('button'); if (!b) return; S.product = b.dataset.p; load(); if (innerWidth < 900 && S.product !== 'srv') panel(false); };
$('rfast').innerHTML = [['ref', 'Rain'], ['vel', 'Velocity'], ['srv', 'Rotation'], ['vil', 'VIL']].map(q => `<button type="button" data-p="${q[0]}" title="${PRODUCTS[q[0]].name}">${q[1]}</button>`).join('');
$('rfast').onclick = e => { const b = e.target.closest('button'); if (b && b.dataset.p !== S.product) { S.product = b.dataset.p; load(); } };
$('rmenu').onclick = () => panel(!$('radarApp').classList.contains('open')); $('rclose').onclick = () => panel(false);
$('rplay').onclick = () => play(!S.play); $('rback').onclick = () => { play(false); step(-1); }; $('rfwd').onclick = () => { play(false); step(1); }; $('rscrub').oninput = e => { play(false); reading(); S.at = +e.target.value; clock(); radar.draw(); };
$('ropac').value = S.opacity * 100; $('ropac').oninput = e => { S.opacity = e.target.value / 100; radar.draw(); keep(); };
$('rdir').value = S.dir; $('rspd').value = S.spd; $('rdir').oninput = e => { reading(); S.dir = +e.target.value; ui(); radar.draw(); keep(); }; $('rspd').oninput = e => { reading(); S.spd = +e.target.value; ui(); radar.draw(); keep(); };
$('rbase').value = S.base; $('rbase').onchange = e => { S.base = e.target.value; setBase(); keep(); };
$('rwarn').checked = S.warn; $('rwarn').onchange = e => { S.warn = e.target.checked; keep(); warnings(); }; $('rfollow').checked = S.follow; $('rfollow').onchange = e => { S.follow = e.target.checked; keep(); held = false; follow(); }; $('rcounty').checked = S.county; $('rcounty').onchange = e => { S.county = e.target.checked; keep(); lines(); };
$('rloc').onclick = () => { say('Finding you…'); map.locate({setView: false, timeout: 9000}); };
let me = null; map.on('locationfound', e => { say(''); if (me) me.remove(); me = L.circleMarker(e.latlng, {pane: 'sites', radius: 7, color: '#fff', weight: 2, fillColor: '#2a8cff', fillOpacity: 1}).addTo(map); const near = SITES.map(s => [e.latlng.distanceTo([s[2], s[3]]), s[0]]).sort((a, b) => a[0] - b[0])[0][1]; map.setView(e.latlng, 9); if (near !== S.site) go(near, false); if (innerWidth < 900) panel(false); });
map.on('locationerror', () => { say('Your location isn’t available. Pick a radar from the list instead.'); setTimeout(() => say(''), 5000); });

/* other radar sites: tap one to switch */
const siteLayer = L.layerGroup().addTo(map);
function dots() { siteLayer.clearLayers(); for (const s of SITES) { const on = s[0] === S.site; L.circleMarker([s[2], s[3]], {pane: 'sites', renderer: siteR, radius: on ? 5 : 6, color: on ? '#f0b020' : '#ffffff', weight: 2, fillColor: on ? '#f0b020' : '#1a2a8f', fillOpacity: 0.9, bubblingMouseEvents: false}).bindTooltip(s[0] + ' ' + s[1]).on('click', () => { if (!on) go(s[0], false); }).addTo(siteLayer); } }
const siteR = L.svg({pane: 'sites'}), warnR = L.svg({pane: 'warn'});   // SVG, so the empty parts let taps through to the map

/* tap the map for the value under your finger */
map.on('click', e => {
  const f = S.list[S.at]; if (!f) return; const p = PRODUCTS[S.product], a = f.lat * RAD, b = e.latlng.lat * RAD, dl = (e.latlng.lng - f.lon) * RAD, d = RE * Math.acos(Math.min(1, Math.sin(a) * Math.sin(b) + Math.cos(a) * Math.cos(b) * Math.cos(dl))), az = (Math.atan2(Math.sin(dl) * Math.cos(b), Math.cos(a) * Math.sin(b) - Math.sin(a) * Math.cos(b) * Math.cos(dl)) / RAD + 360) % 360;
  const i = Math.floor(d / f.gate); let t = 'Outside this radar’s range'; if (i < f.bins) { const raw = f.data[Math.floor(az * 2) % 720 * f.bins + i]; let v = valueOf(f, raw, p); if (v !== null && p.srv) v -= S.spd * Math.cos((az - S.dir - 180) * RAD); t = v === null ? (raw === 1 && p.stops === VEL ? 'Range folded' : 'Nothing detected') : p.cat ? p.cat[v][0] : p.stops === VEL ? Math.abs(v).toFixed(0) + ' mph ' + (v < 0 ? 'toward' : 'away from') + ' the radar' : v.toFixed(p.dec === undefined ? 1 : p.dec) + ' ' + p.unit; }
  const R4 = RE * 4 / 3, beam = (Math.sqrt(d * d + R4 * R4 + 2 * d * R4 * Math.sin((f.elev || 0.5) * RAD)) - R4) * 3280.84;
  reading(); tapped = L.popup({className: 'rpop'}).setLatLng(e.latlng).setContent(`<b>${t}</b><br>${Math.round(d * 0.621371)} miles from ${S.site}` + (p.codes.length > 1 && i < f.bins ? `<br>Beam about ${(Math.round(beam / 100) * 100).toLocaleString()} ft above the radar` : '')).openOn(map);
});

/* county and state lines */
let topo = null, lineLayer = null, lineTurn = 0;
async function lines() {
  const turn = ++lineTurn;
  try { if (!topo) { const r = await fetch('https://cdn.jsdelivr.net/npm/us-atlas@3.0.1/counties-10m.json'), t = await r.json(); topo = {c: topojson.mesh(t, t.objects.counties, (a, b) => a !== b && (a.id / 1000 | 0) === (b.id / 1000 | 0)).coordinates, s: topojson.mesh(t, t.objects.states).coordinates}; } } catch (e) { return; }
  if (turn !== lineTurn) return; if (lineLayer) lineLayer.remove(); const s = siteOf(S.site), near = l => l.some(q => Math.abs(q[1] - s[2]) < 6 && Math.abs(q[0] - s[3]) < 8), flip = a => a.map(l => l.map(q => [q[1], q[0]])), o = {renderer: lineR, interactive: false};
  lineLayer = L.layerGroup([...(S.county ? [L.polyline(flip(topo.c.filter(near)), {...o, color: '#c8d4e8', weight: 0.7, opacity: 0.45})] : []), L.polyline(flip(topo.s), {...o, color: '#ffffff', weight: 1.6, opacity: 0.85})]).addTo(map);
}
const lineR = L.canvas({pane: 'lines'});

/* warnings in effect */
const WC = {'Tornado Warning': '#ff2020', 'Severe Thunderstorm Warning': '#ffd000', 'Flash Flood Warning': '#30e060', 'Snow Squall Warning': '#ff60d0', 'Special Marine Warning': '#ff9a30'}, warnLayer = L.layerGroup().addTo(map); let warnShapes = [];
const esc = t => String(t || '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
async function warnings() {
  if (!S.warn) { warnLayer.clearLayers(); warnShapes = []; $('rwcount').textContent = ''; return; }
  try { const r = await fetch('https://api.weather.gov/alerts/active?status=actual&event=' + encodeURIComponent(Object.keys(WC).join(','))); if (!r.ok) throw new Error('alerts'); const j = await r.json(); if (!S.warn) return; warnLayer.clearLayers(); warnShapes = [];
    for (const f of j.features || []) { if (!f.geometry || f.geometry.type !== 'Polygon') continue; const a = f.properties, col = WC[a.event] || '#fff', pts = f.geometry.coordinates[0].map(q => [q[1], q[0]]); warnShapes.push({pts, col});
      L.polygon(pts, {pane: 'warn', renderer: warnR, color: '#000', weight: 5, fill: false, interactive: false}).addTo(warnLayer);
      L.polygon(pts, {pane: 'warn', renderer: warnR, color: col, weight: 2.5, fill: false, bubblingMouseEvents: false}).bindPopup(`<b>${esc(a.event)}</b><br>${esc(a.areaDesc)}<br>Until ${new Date(a.ends || a.expires).toLocaleTimeString('en-US', {hour: 'numeric', minute: '2-digit'})}`, {className: 'rpop'}).addTo(warnLayer); }
    $('rwcount').textContent = warnShapes.length ? warnShapes.length + ' in effect nationwide' : 'none in effect';
  } catch (e) { $('rwcount').textContent = 'didn’t load, check weather.gov'; }
}

/* save what is on screen as a picture, ready for a graphic */
function picture() {
  const f = S.list[S.at]; if (!f) return null; const sz = map.getSize(), k = Math.max(1, Math.min(3, 1920 / sz.x)), c = document.createElement('canvas'), x = c.getContext('2d'), box = $('rmap').getBoundingClientRect(); c.width = Math.round(sz.x * k); c.height = Math.round(sz.y * k); x.scale(k, k); x.fillStyle = '#0e1428'; x.fillRect(0, 0, sz.x, sz.y);
  const put = e => { const r = e.getBoundingClientRect(); if (r.width) try { x.drawImage(e, r.left - box.left, r.top - box.top, r.width, r.height); } catch (_) {} };
  document.querySelectorAll('#rmap .leaflet-tile-pane img.leaflet-tile-loaded').forEach(put); put($('rcanvas')); map.getPane('lines').querySelectorAll('canvas').forEach(put);
  for (const w of warnShapes) { x.beginPath(); w.pts.forEach(q => { const p = map.latLngToContainerPoint(q); x.lineTo(p.x, p.y); }); x.closePath(); x.lineWidth = 5; x.strokeStyle = '#000'; x.stroke(); x.lineWidth = 2.5; x.strokeStyle = w.col; x.stroke(); }
  paintNames(x, sz);
  const p = PRODUCTS[S.product]; x.fillStyle = 'rgba(8,12,24,.9)'; x.fillRect(0, 0, sz.x, 46); x.fillStyle = '#f39a1e'; x.fillRect(0, 46, sz.x, 3); x.fillStyle = '#fff'; x.textBaseline = 'middle'; x.font = '700 18px Oswald,Arial'; x.fillText('FIRST WARN RADAR', 12, 24); const w = x.measureText('FIRST WARN RADAR').width; x.fillStyle = '#f0b020'; x.font = '600 14px Barlow,Arial'; if (sz.x > 640) x.fillText(p.short + ' · ' + siteOf(S.site)[1], 28 + w, 24); x.textAlign = 'right'; x.fillText($('rtime').textContent, sz.x - 12, 24);
  if (!p.cat) { const lo = p.stops[0][0], hi = p.stops[p.stops.length - 1][0], W = Math.min(360, sz.x - 40), y0 = sz.y - 64, g = x.createLinearGradient(20, 0, 20 + W, 0); p.stops.forEach(s => g.addColorStop((s[0] - lo) / (hi - lo), s[1])); x.fillStyle = 'rgba(8,12,24,.85)'; x.fillRect(10, y0, W + 20, 40); x.fillStyle = g; x.fillRect(20, y0 + 6, W, 12); x.fillStyle = '#fff'; x.textAlign = 'center'; x.font = '600 12px Barlow,Arial'; p.ticks.forEach(t => x.fillText(t, 20 + (t - lo) / (hi - lo) * W, y0 + 29)); }
  x.textAlign = 'right'; x.font = '500 10px Barlow,Arial'; x.fillStyle = '#fff'; x.fillText('NWS NEXRAD · ' + (S.base === 'sat' ? 'USGS · ' : '') + 'U.S. Census', sz.x - 8, sz.y - 9); return c;
}
$('rsave').onclick = () => { try { const c = picture(); if (!c) return say('There is no radar picture to save yet.'); c.toBlob(b => { if (!b) return say('The picture couldn’t be saved.'); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'first-warn-radar-' + S.site + '-' + S.product + '.png'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4); }); } catch (e) { say('The picture couldn’t be saved.'); } };

/* ---------- start ---------- */
setBase(); radar.addTo(map); new Names().addTo(map); dots(); lines(); warnings(); load();
setInterval(() => { if (!document.hidden) load(true); }, 60000); setInterval(() => { if (!document.hidden) warnings(); }, 90000); setInterval(clock, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) { load(true); warnings(); } });
document.addEventListener('keydown', e => { if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) || $('rmap').contains(e.target)) return; if (e.key === 'ArrowLeft') { play(false); step(-1); } if (e.key === 'ArrowRight') { play(false); step(1); } });
new ResizeObserver(() => map.invalidateSize({pan: false})).observe($('rmap'));
window.FWRADAR = {S, map, picture, decode, valueOf, PRODUCTS};
})();
