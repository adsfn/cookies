# Design & BPY Generation Rulebook

## Standard finish for all recipes

Retain the supplied photographs as the colour source. Trace the baked outline and distinct features before adding small folds, uneven browning, cavities and fine pores. Keep toppings attached as the surface moves. Use separate roughness for glaze, chocolate and crumb, with irregular facets for salt and sugar. Use weighted normals across neighbouring triangles and preserve sharp cut edges. Compare the Cycles render with the reference, then inspect the actual browser lighting on the carousel, recipe and mobile views.

Run the finishing pass once on clean exports. For the original six, the source assets are in commit `705f94a`. Extract them to a separate folder with `git archive -o source.zip 705f94a assets` and unpack the zip. Supply the extracted assets directory and a different output directory to Blender.

```
blender --background --factory-startup --python-exit-code 1 --python modeling/finish.py -- --render source/assets finished
```

Copy the reviewed GLBs into assets. Oat & Date uses its separate JPEG and adds the oats and dates at runtime. Cycles uses subsurface scattering and crystal transmission. The browser uses baked recess shading, normal and roughness maps and a shared lighting setup. Add new recipes to RECIPES in finish.py with their own parameters and keep the unprocessed exports for future edits.

## Chocolate Chip Cookies

Run `modeling/chocolate.py` with the uploaded 360 × 640 MOV and a clean output folder. Use frame 107 at 30 fps for the cookie at the bottom of the board. Trace its irregular edges, raise the three pieces of chopped chocolate and preserve the cracked ring around the centre. Estimate a 70 mm diameter. Extend only the rim pixels to the texture boundary to exclude hands, captions and other cookies. Run `finish.py` with that folder as its source and a new destination. The first slot now loads this GLB with the same viewer as the other five.

## High Protein Cinnamon Bites

Use the plate views to estimate a 48 mm wide bite with a 31 mm crown, tapered shoulder and flat base. Run `modeling/cinnamon.py` with frames 1, 4, 5 and 6 in that order followed by the output folder. Sample the toasted base from the right-hand bite in the bowl, blend the plate and hand views around the sides and project the face from frame 6 onto the crown. Keep fingers, plate and captions outside the texture. Anchor separate sugar facets to the crust.

## Peanut Butter Sandwiches

Trace both edges of the intact upper sandwich in screenshot 5. Correct for perspective and use the same coordinates for the crown texture and fork relief. Blend the edges into the corresponding biscuit profiles from screenshot 3. Keep the plate, fingers and lettering outside the texture.

Follow Sydney Sollman’s reel for the twin lobes, deep fork impressions and golden almond crumb. Estimate two 10.3 mm biscuits and a 2.6 mm peanut butter seam. Offset the paired biscuits slightly and mirror the photographed surface onto the unseen underside. Model the filling as a separate glossy layer that bulges at the waist.

## Sweet Potato Brownies

Use the centre of the tray in photo 4 for the top and the cut piece in photo 3 for crumb colour. Follow the six photographed chips with shallow raised faces and individual gloss. Reconstruct the four sides from the exposed crumb.

Use the lifted piece in Christina Frangipane’s June 24 reel for the square cut, height and chocolate distribution. Estimate a 60 mm square with a 23 mm crumb. Break the cut edges into small facets, retain a thin top crust and recess the chocolate into the surface. Scatter flakes of salt sparingly. Use rough cocoa crumb and tighter chocolate reflections.

## Glazed Apple Fritters

Trace the right-hand fritter in the middle row of photo 5. Use photos 1–4 for the folded sides and estimate a 90 mm width and 35 mm crown. Keep the exposed apple pockets, uneven lobes and pale glaze bead. Project only the pastry onto the facets. Give the glaze a tighter reflection than the base. Reconstruct the hidden underside with an inset, toasted foot. Keep the web guide points on the edge, centre and apple pieces.

## Brown Butter Banana Bread

Build a whole, hand-scooped cookie for the second slot in Crumb & Co. Use the first screenshot for its outline and the fourth for scale. Use the second for the low shoulder and raised centre. The third, fifth and sixth show how chocolate, salt and moist crumb meet. Keep the cookie intact, with the interior visible only through fissures.

## Shape and material

- Start at about 85 mm across and 18 mm high. These dimensions are estimates from the hand-held views. Use an uneven perimeter, a flat baked base and several narrow chamfers leading to a caramelised rim.
- Construct the crown from irregular raised plates. Branch the seams, varying their depth and width. Use flat triangles and angled transitions throughout. Recalculate outward normals and add weighted normals for crisp faces. Avoid smooth primitives, subdivision and NURBS.
- Aim for photographic realism at the size of the recipe page. Layer toasted ridges, moist recesses, small pores and granular almond crumb at different scales. Keep the centre golden and the edges amber.
- Embed 7–11 visible chocolate pieces at varied depths. Mix softened tips, broken chunks and glossy pools. Let the surrounding dough cover parts of their edges. Scatter small translucent salt crystals unevenly.
- Use dielectric Principled materials with distinct roughness, procedural variation and micro-bump. Keep dough comparatively matte, chocolate glossy and salt bright. Use a neutral three-point Cycles rig with warm highlights.

## Delivery and review

Keep dimensions, seed and resolution together in a repeatable Blender Python script. Separate dough, chocolate, salt and studio in named collections. Save a detailed editable master and derive a lighter web mesh with baked surface detail. Preserve the other five models, carousel, hover, recipe rotation, thumbnails and ingredient pins. Check the whole silhouette and close-up in Cycles and the browser, including phone scale. Prefer a smaller download where additional faces are invisible.
