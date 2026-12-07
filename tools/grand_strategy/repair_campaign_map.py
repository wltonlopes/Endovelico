#!/usr/bin/env python3
"""
Repara e subdivide o mapa de campanha (grand_strategy).

Problema: as máscaras e as bordas eram redesenhadas, cada província sozinha, a partir do
contorno suavizado (Chaikin) do provinces.geojson. Cada uma encolhia nos cantos: nos
encontros de três províncias sobravam "estrelas" vazias, os mares não chegavam à borda do
mapa, e o polígono guardava só a maior parte de cada província (ilhas inteiras, como as
Pequenas Ilhas da Sonda, ficavam sem dono). Lagos e o Mar de Azov não eram de ninguém.

Aqui tudo sai de UMA partição do mapa (cada pixel da arte de 4096x2048 pertence a exatamente
uma província):
  1. parte das máscaras 1:1 originais (tools/warfield/map/source/provinces);
  2. mares novos onde havia mar sem província (Mar Branco, Mar de Azov);
  3. água sem dono vai para o mar vizinho (lagos: para a província em volta); terra sem dono
     (ilhotas) para a terra mais próxima;
  4. tiras finas de uma província entrando na outra (longe da água) passam à vizinha;
  5. as províncias de terra muito extensas são divididas (SPLITS, por sementes; o código
     antigo fica com uma das partes, saves e tribos continuam válidos);
  6. refaz posição, bbox, maskSize, centro, área, geometria e vizinhanças (links);
  7. máscaras em 2x e bordas dos blocos do mapa a partir da MESMA partição suavizada (o
     borrão de indicadores que somam 1 em todo pixel): as cores se encontram sem frestas e as
     bordas fecham.

Rodar da raiz do mod: python3 tools/grand_strategy/repair_campaign_map.py [--preview x.png]
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

GEO = 'campaigns/grand_strategy/data/provinces.geojson'
ART = 'tools/warfield/map/source/campaign_map.png'
SRC_MASKS = 'tools/warfield/map/source/provinces/'
OUT_MASKS = 'art/textures/ui/campaigns/grand_strategy/provinces/'
MAP_DIR = 'art/textures/ui/campaigns/grand_strategy/map/'
TILES = 'campaigns/grand_strategy/data/map_tiles.json'
W, H = 4096, 2048
SCALE = 2            # blocos e máscaras em 2x
TILE = 1024
BORDER_COLOR = (40, 28, 18, 175)
SIGMA = 0.85         # suavização das fronteiras (pixels da arte)

# Mares sem província: (código, nome, ponto dentro dele).
NEW_SEAS = [
	("white_sea", "White Sea", (2100, 60)),
	("maeotis", "Sea of Azov (Maeotis)", (2165, 441)),
]

# Divisões: província -> [(código, nome, (x, y) da semente, civs, terreno)]; nome/civs/terreno
# None = os da província original. O primeiro item com o código original fica com o código.
SPLITS = {
	"nunavut": [("nunavut", None, (480, 200), None, None),
		("kitlineq", "Kitlineq (Victoria Island)", (300, 170), None, None),
		("qikiqtaaluk", "Qikiqtaaluk (Baffin Island)", (690, 190), None, None)],
	"wushu": [("wushu", "Milan (Lop Nur)", (2980, 250), None, None),
		("kashgar", "Kashgar", (2760, 240), ["tocha"], None),
		("turpan", "Turpan", (3140, 120), ["tocha"], "cold")],
	"iacutia": [("iacutia", None, (3470, 150), None, None),
		("verkhoyansk", "Verkhoyansk", (3290, 40), None, "arctic"),
		("vilyuy", "Vilyuy", (3630, 290), None, None)],
	"mongolia": [("mongolia", None, (3080, 420), None, None),
		("khangai", "Khangai", (2960, 320), None, "steppe"),
		("gobi", "Gobi", (3070, 600), None, "desert")],
	"arctic_siberia": [("arctic_siberia", None, (2980, 110), None, None),
		("taymyr", "Taymyr", (2520, 110), None, None)],
	"finland": [("finland", None, (2030, 180), None, "cold"),
		("lapland", "Lapland (Sapmi)", (2080, 45), None, None),
		("kola", "Kola", (2280, 110), None, None)],
	"massagetae": [("massagetae", None, (2560, 420), None, None),
		("kangju", "Kangju", (2700, 360), None, "steppe")],
	"amur": [("amur", None, (3420, 260), None, None),
		("aldan", "Aldan", (3260, 120), None, None)],
	"kebec": [("kebec", None, (700, 500), None, None),
		("labrador", "Labrador", (760, 350), None, "cold"),
		("eeyou", "Eeyou (James Bay)", (610, 400), None, "cold")],
	"canada": [("canada", "Canada", (300, 320), None, None),
		("athabasca", "Athabasca", (470, 430), None, None)],
	"noongar": [("noongar", None, (3390, 1610), None, None),
		("pilbara", "Pilbara", (3440, 1460), None, None)],
	"sogdia": [("sogdia", None, (2690, 560), None, None),
		("ferghana", "Ferghana", (2780, 480), None, None)],
	"zimbabwe": [("zimbabwe", None, (2060, 1570), None, None),
		("zambezi", "Zambezi", (2010, 1420), None, "savanna")],
	"ushuaia": [("ushuaia", "Ushuaia (Tierra del Fuego)", (700, 1990), None, None),
		("aonikenk", "Aonikenk (Patagonia)", (730, 1860), None, "steppe")],
	"kamchatka": [("kamchatka", None, (4045, 200), None, None),
		("kolyma", "Kolyma", (3880, 60), None, "arctic")],
	"kulin": [("kulin", None, (3810, 1710), None, None),
		("wiradjuri", "Wiradjuri", (3800, 1610), None, None)],
	"amazon_eastern": [("amazon_eastern", None, (850, 1240), None, None),
		("marajoara", "Marajoara", (980, 1185), None, None)],
	"scandinavia": [("scandinavia", "Svealand", (1890, 190), None, None),
		("nordvegr", "Nordvegr (Norway)", (1800, 110), None, None)],
	"arrernte": [("arrernte", None, (3600, 1560), None, None),
		("kaurna", "Kaurna", (3625, 1690), None, "temp")],
	"inside_passage": [("inside_passage", None, (90, 300), None, None),
		("dene", "Dene", (200, 230), None, None)],
	"tibet": [("tibet", "Tibet (U-Tsang)", (3010, 680), None, None),
		("changtang", "Changtang", (2900, 600), None, "cold")],
	"pindorama": [("pindorama", None, (990, 1540), None, None),
		("tupinamba", "Tupinamba", (1120, 1450), None, None)],
	"aestia": [("aestia", None, (1990, 260), None, None),
		("livonia", "Livonia", (2110, 190), None, None)],
	"fezzan": [("fezzan", None, (1670, 820), None, None),
		("tibesti", "Tibesti", (1810, 860), None, None)],
	"yi": [("yi", None, (3270, 720), None, None),
		("dian", "Dian", (3300, 620), None, None)],
}


def pot(n):
	return 1 << (max(1, int(n)) - 1).bit_length()


def water_mask():
	img = np.array(Image.open(ART).convert('RGB')).astype(int)
	r, g, b = img[..., 0], img[..., 1], img[..., 2]
	water = (b > r + 15) & (b >= g - 5)
	water = cv2.morphologyEx(water.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
	return water


def load_partition(feats):
	label = np.zeros((H, W), np.int32)
	for i, f in enumerate(feats, 1):
		p = f['properties']
		m = np.array(Image.open(SRC_MASKS + p['code'] + '.png').convert('RGBA'))[..., 3] > 127
		w, h = p['bbox']['w'], p['bbox']['h']
		x, y = p['position']['x'], p['position']['y']
		m = m[:h, :w][:H - y, :W - x]
		sub = label[y:y + m.shape[0], x:x + m.shape[1]]
		sub[m & (sub == 0)] = i
	return label


def fill_from(label, targets, allowed):
	"""Pixels `targets` recebem o rótulo do pixel mais próximo em `allowed`."""
	if not targets.any() or not allowed.any():
		return
	_, (iy, ix) = ndi.distance_transform_edt(~allowed, return_indices=True)
	label[targets] = label[iy[targets], ix[targets]]


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument('--preview', help='só desenha a partição neste png')
	ap.add_argument('--skip-tiles', action='store_true')
	args = ap.parse_args()

	geo = json.load(open(GEO))
	feats = geo['features']
	props = [f['properties'] for f in feats]
	label = load_partition(feats)
	water = water_mask()
	print('sem província no começo: %d px' % (label == 0).sum())

	def add_province(p):
		feats.append({'type': 'Feature', 'properties': p, 'geometry': {'type': 'Polygon', 'coordinates': [[]]}})
		props.append(p)
		return len(props)

	# 2. mares novos
	gaps, _ = ndi.label(label == 0)
	for code, name, (x, y) in NEW_SEAS:
		k = gaps[y, x]
		if not k:
			print('mar novo sem área livre:', code)
			continue
		i = add_province({'capital': None, 'culture': None, 'civs': [], 'terrain': None, 'mapTypes': [], 'resources': None,
			'religion': None, 'population': None, 'code': code, 'name': name, 'provinceType': 'sea'})
		label[gaps == k] = i
		print('mar novo:', code, (gaps == k).sum(), 'px')

	is_sea = lambda: np.array([False] + [p['provinceType'] == 'sea' for p in props])

	# 3. preenche o que sobrou
	sea_lut = is_sea()
	gaps, n = ndi.label(label == 0)
	sea_px = sea_lut[label] & (label > 0)
	land_px = ~sea_lut[label] & (label > 0)
	near_sea = ndi.binary_dilation(sea_px, iterations=3)
	water_gap = np.zeros_like(water)
	land_gap = np.zeros_like(water)
	for k, sl in enumerate(ndi.find_objects(gaps), 1):
		blob = gaps[sl] == k
		if water[sl][blob].mean() > 0.5:
			if near_sea[sl][blob].any():
				water_gap[sl] |= blob
			else:
				land_gap[sl] |= blob      # lago: fica com a terra em volta
		else:
			land_gap[sl] |= blob
	fill_from(label, water_gap, sea_px)
	fill_from(label, land_gap, land_px)
	print('sem província depois de preencher: %d px' % (label == 0).sum())

	# 4. tiras finas de terra dentro da terra
	sea_lut = is_sea()
	near_water = ndi.binary_dilation(water, iterations=3)
	kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
	moved = 0
	for i, sl in enumerate(ndi.find_objects(label), 1):
		if sl is None or sea_lut[i]:
			continue
		y0, x0 = max(0, sl[0].start - 4), max(0, sl[1].start - 4)
		y1, x1 = min(H, sl[0].stop + 4), min(W, sl[1].stop + 4)
		sub = label[y0:y1, x0:x1]
		own = sub == i
		opened = cv2.morphologyEx(own.astype(np.uint8), cv2.MORPH_OPEN, kern) > 0
		strand = own & ~opened & ~near_water[y0:y1, x0:x1]
		# só tiras (pedaços de 15 px ou mais), não o serrilhado das bordas
		cl, cn = ndi.label(strand, structure=np.ones((3, 3)))
		sizes = np.bincount(cl.ravel())
		strand = np.isin(cl, [k for k in range(1, cn + 1) if sizes[k] >= 15])
		if not strand.any():
			continue
		other = (sub > 0) & (sub != i) & ~sea_lut[sub]
		if not other.any():
			continue
		before = sub.copy()
		fill_from(sub, strand, other)
		moved += int((before != sub).sum())
	print('tiras reatribuídas: %d px' % moved)

	# 5. divisões
	code_index = {p['code']: i for i, p in enumerate(props, 1)}
	for parent, parts in SPLITS.items():
		pi = code_index.get(parent)
		if not pi:
			print('divisão: província inexistente', parent)
			continue
		area = label == pi
		if not area.any():
			continue
		base = dict(props[pi - 1])
		indices = []
		seeds = []
		for code, name, (x, y), civs, terrain in parts:
			if code == parent:
				i = pi
				if name:
					props[pi - 1]['name'] = name
				if civs:
					props[pi - 1]['civs'] = civs
				if terrain:
					props[pi - 1]['terrain'] = terrain
					props[pi - 1]['mapTypes'] = [terrain]
			else:
				p = {k: v for k, v in base.items() if k not in ('position', 'bbox', 'maskSize', 'centerpoint', 'area', 'links')}
				p['capital'] = None
				p.update({'code': code, 'name': name or base['name'], 'civs': civs or base.get('civs', []),
					'terrain': terrain or base.get('terrain'), 'mapTypes': [terrain] if terrain else base.get('mapTypes', [])})
				i = add_province(p)
				code_index[code] = i
			indices.append(i)
			seeds.append((x, y))
		ys, xs = np.nonzero(area)
		d = np.stack([(xs - sx) ** 2 + (ys - sy) ** 2 for sx, sy in seeds])
		label[ys, xs] = np.array(indices)[np.argmin(d, axis=0)]
		print('dividida: %s -> %s' % (parent, ', '.join('%s (%d px)' % (props[i - 1]['code'], (label == i).sum()) for i in indices)))

	if args.preview:
		rng = np.random.default_rng(3)
		colours = rng.integers(40, 255, (len(props) + 1, 3))
		colours[0] = 0
		art = np.array(Image.open(ART).convert('RGB')).astype(float)
		img = (art * 0.45 + colours[label] * 0.55)
		edge = (label != np.roll(label, 1, 0)) | (label != np.roll(label, 1, 1))
		img[edge] = 0
		img[label == 0] = [255, 0, 0]
		Image.fromarray(img.astype(np.uint8)).save(args.preview)
		print('preview:', args.preview)
		return

	write_everything(geo, feats, props, label)
	if not args.skip_tiles:
		draw_map(props, label)


def write_everything(geo, feats, props, label):
	sea_lut = np.array([False] + [p['provinceType'] == 'sea' for p in props])
	live = []
	objects = ndi.find_objects(label)
	os.makedirs(SRC_MASKS, exist_ok=True)
	for i, p in enumerate(props, 1):
		sl = objects[i - 1] if i - 1 < len(objects) else None
		if sl is None:
			print('província sem área (removida):', p['code'])
			continue
		live.append(i)
		y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
		m = label[y0:y1, x0:x1] == i
		w, h = x1 - x0, y1 - y0
		# fonte 1:1 (verdade da partição)
		rgba = np.zeros((pot(h), pot(w), 4), np.uint8)
		rgba[:h, :w, :3] = 255
		rgba[:h, :w, 3] = m * 255
		Image.fromarray(rgba, 'RGBA').save(SRC_MASKS + p['code'] + '.png', optimize=True)
		# centro: ponto mais interno da maior parte
		cl, cn = ndi.label(m)
		big = (cl == (np.argmax(np.bincount(cl.ravel())[1:]) + 1)) if cn > 1 else m
		dt = ndi.distance_transform_edt(np.pad(big, 1))[1:-1, 1:-1]
		cy, cx = np.unravel_index(np.argmax(dt), dt.shape)
		cnts, _ = cv2.findContours(big.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
		cnt = cv2.approxPolyDP(max(cnts, key=cv2.contourArea), 1.0, True)[:, 0, :]
		ring = [[float(x + x0), -float(y + y0)] for x, y in cnt]
		ring.append(ring[0])
		# a máscara da interface cobre 1 px a mais de cada lado (a suavização vaza um pouco)
		px0, py0 = max(0, x0 - 1), max(0, y0 - 1)
		pw, ph = min(W, x1 + 1) - px0, min(H, y1 + 1) - py0
		p['position'] = {'x': int(px0), 'y': int(py0)}
		p['bbox'] = {'w': int(pw), 'h': int(ph)}
		p['maskSize'] = [pot(pw), pot(ph)]
		p['centerpoint'] = [int(cx + x0), int(cy + y0)]
		p['area'] = int(m.sum())
		feats[i - 1]['geometry'] = {'type': 'Polygon', 'coordinates': [ring]}

	# vizinhanças (mesma regra do postedit_provinces.py)
	def grow(m, r):
		return cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0
	links = {i: set() for i in live}
	for i in live:
		sl = objects[i - 1]
		pad = 12
		y0, y1 = max(0, sl[0].start - pad), min(H, sl[0].stop + pad)
		x0, x1 = max(0, sl[1].start - pad), min(W, sl[1].stop + pad)
		sub = label[y0:y1, x0:x1]
		own = sub == i
		touch = set(np.unique(sub[grow(own, 3)]).tolist())
		for k in np.unique(sub[grow(own, 3 if sea_lut[i] else 8)]).tolist():
			if not k or k == i or k not in links:
				continue
			if (sea_lut[i] or sea_lut[k]) and k not in touch:
				continue
			links[i].add(k)
			links[k].add(i)
	for i in live:
		if links[i]:
			continue
		m = label == i
		dist = ndi.distance_transform_edt(~m)
		d = np.where((label > 0) & ~m, dist, np.inf)
		y, x = np.unravel_index(np.argmin(d), d.shape)
		links[i].add(label[y, x])
		links[label[y, x]].add(i)
	geo['features'] = [feats[i - 1] for i in live]
	for i in live:
		feats[i - 1]['properties']['links'] = sorted(props[k - 1]['code'] for k in links[i])
	json.dump(geo, open(GEO, 'w'), ensure_ascii=False)
	print('províncias:', len(live), '(terra %d, mar %d)' % (sum(1 for i in live if not sea_lut[i]), sum(1 for i in live if sea_lut[i])))

	# máscaras da interface em 2x, suavizadas (indicador borrado: a soma das vizinhas é 1)
	for i in live:
		p = props[i - 1]
		x0, y0 = p['position']['x'], p['position']['y']
		w, h = p['bbox']['w'], p['bbox']['h']
		pad = 4
		ax0, ay0 = max(0, x0 - pad), max(0, y0 - pad)
		ax1, ay1 = min(W, x0 + w + pad), min(H, y0 + h + pad)
		ind = (label[ay0:ay1, ax0:ax1] == i).astype(np.float32)
		big = cv2.resize(ind, ((ax1 - ax0) * SCALE, (ay1 - ay0) * SCALE), interpolation=cv2.INTER_NEAREST)
		alpha = cv2.GaussianBlur(big, (0, 0), SIGMA * SCALE)
		ox, oy = (x0 - ax0) * SCALE, (y0 - ay0) * SCALE
		alpha = alpha[oy:oy + h * SCALE, ox:ox + w * SCALE]
		ms = p['maskSize']
		rgba = np.zeros((ms[1] * SCALE, ms[0] * SCALE, 4), np.uint8)
		rgba[:alpha.shape[0], :alpha.shape[1], :3] = 255
		rgba[:alpha.shape[0], :alpha.shape[1], 3] = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
		Image.fromarray(rgba, 'RGBA').save(OUT_MASKS + p['code'] + '.png', optimize=True)
	# máscaras de províncias que deixaram de existir
	codes = {props[i - 1]['code'] for i in live}
	for name in os.listdir(OUT_MASKS):
		if name.endswith('.png') and name[:-4] not in codes:
			os.remove(OUT_MASKS + name)
			print('máscara removida:', name)


def smooth_labels(label, sigma, out_size):
	"""Partição suavizada: rótulo de maior peso depois de borrar os indicadores (na resolução de saída)."""
	h, w = label.shape
	present = np.unique(label)
	best = np.zeros(out_size[::-1], np.float32)
	result = np.zeros(out_size[::-1], np.int32)
	for k in present:
		if not k:
			continue
		ind = cv2.resize((label == k).astype(np.float32), out_size, interpolation=cv2.INTER_NEAREST)
		if sigma > 0:
			ind = cv2.GaussianBlur(ind, (0, 0), sigma)
		take = ind > best
		best[take] = ind[take]
		result[take] = k
	return result


def border_layer(grid, is_land, width_px):
	edge = np.zeros(grid.shape, bool)
	for a, b, sl in ((grid[:, :-1], grid[:, 1:], (slice(None), slice(None, -1))), (grid[:-1, :], grid[1:, :], (slice(None, -1), slice(None)))):
		edge[sl] |= (a != b) & is_land[a] & is_land[b]
	mask = Image.fromarray((edge * 255).astype(np.uint8))
	if width_px > 1:
		mask = mask.filter(ImageFilter.MaxFilter(2 * (int(width_px) // 2) + 1))
	mask = mask.filter(ImageFilter.GaussianBlur(0.7))
	alpha = mask.point(lambda v: min(BORDER_COLOR[3], int(v * BORDER_COLOR[3] / 255 * 2.2)))
	layer = Image.new('RGBA', mask.size, BORDER_COLOR[:3] + (0,))
	layer.putalpha(alpha)
	return layer


def draw_map(props, label):
	is_land = np.array([False] + [p['provinceType'] != 'sea' for p in props])
	source = Image.open(ART).convert('RGB')
	# visão geral (1x)
	grid = smooth_labels(label, SIGMA, (W, H))
	over = source.convert('RGBA')
	over.alpha_composite(border_layer(grid, is_land, 1))
	over.convert('RGB').save(MAP_DIR + 'overview.png', optimize=True)
	print('overview.png')
	src_tile = TILE // SCALE
	columns, rows = W // src_tile, H // src_tile
	pad = 8
	for row in range(rows):
		for column in range(columns):
			x0, y0 = column * src_tile, row * src_tile
			bx0, by0, bx1, by1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x0 + src_tile + pad), min(H, y0 + src_tile + pad)
			region = source.crop((bx0, by0, bx1, by1)).resize(((bx1 - bx0) * SCALE, (by1 - by0) * SCALE), Image.LANCZOS)
			region = region.filter(ImageFilter.UnsharpMask(radius=1.6, percent=70, threshold=2))
			g = smooth_labels(label[by0:by1, bx0:bx1], SIGMA * SCALE, ((bx1 - bx0) * SCALE, (by1 - by0) * SCALE))
			layer = border_layer(g, is_land, SCALE)
			region = region.convert('RGBA')
			region.alpha_composite(layer)
			left, top = (x0 - bx0) * SCALE, (y0 - by0) * SCALE
			region.crop((left, top, left + TILE, top + TILE)).convert('RGB').save(MAP_DIR + 'tile_%d_%d.png' % (column, row), compress_level=6)
		print('linha %d/%d de blocos' % (row + 1, rows))
	json.dump({'columns': columns, 'rows': rows, 'size': src_tile, 'scale': SCALE}, open(TILES, 'w'))


if __name__ == '__main__':
	main()
