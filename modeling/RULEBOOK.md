# Design & BPY Generation Rulebook

## Standard finish for all recipes

Retain the supplied photographs as the colour source. Trace the baked outline and distinct features before adding small folds, uneven browning, cavities and fine pores. Keep toppings attached as the surface moves. Use separate roughness for glaze, chocolate and crumb, with irregular facets for salt and sugar. Use weighted normals across neighbouring triangles and preserve sharp cut edges. Compare the Cycles render with the reference, then inspect the actual browser lighting on the carousel, recipe and mobile views.

Run the finishing pass once on clean exports. For the original six, the source assets are in commit `705f94a`. Extract them to a separate folder with `git archive -o source.zip 705f94a assets` and unpack the zip. Supply the extracted assets directory and a different output directory to Blender.

```
blender --background --factory-startup --python-exit-code 1 --python modeling/finish.py -- --render source/assets finished
```

Copy the reviewed GLBs into assets. Oat & Date uses its separate JPEG and adds the oats and dates at runtime. Cycles uses subsurface scattering and crystal transmission. The browser uses baked recess shading, normal and roughness maps and a shared lighting setup. Add new recipes to RECIPES in finish.py with their own parameters and keep the unprocessed exports for future edits.

## Chocolate Chip Cookies

Run `modeling/chocolate.py` with the folder containing `5-Photo-5.jpg` and `2-Photo-2.jpg` and a clean output folder. The foreground cookie in photo 5 supplies the outline and three chocolate chunks. Photo 2 adds detail to the front crust. Both views feed a 768 × 768 projection. The model assumes a 70 mm diameter and extends the toasted rim onto the sides. Run `finish.py` with the output folder as its source and a new destination. The first slot loads the finished GLB.

## High Protein Cinnamon Bites

Use the plate views to estimate a 48 mm wide bite with a 31 mm crown, tapered shoulder and flat base. Run `modeling/cinnamon.py` with frames 1, 4, 5 and 6 in that order followed by the output folder. Sample the toasted base from the right-hand bite in the bowl, blend the plate and hand views around the sides and project the face from frame 6 onto the crown. Keep fingers, plate and captions outside the texture. Anchor separate sugar facets to the crust.

## Peanut Butter Sandwiches

Run `modeling/peanut.py` in background Blender. After `--`, pass the 2786 × 1260 plate close-up (1), the 793 × 833 overhead view (4), the 989 × 736 side view (6) and an empty output folder, in that order. Then run `finish.py` on that folder with a separate destination to bake contact shadows and export the web model.

Trace each four-tine impression separately on the central sandwich in image 4. Give each round its own 640 px square on the texture map. Wrap the crumb from images 1 and 6 around the shoulders and keep fingers and backgrounds out of the texture. Offset the lower pair and let the filling spill slightly at the front join. The images show different sandwiches, so the model combines their proportions. The 70 mm length, 11.45 mm biscuit thickness and 2.6 mm gap are estimates based on image 6.

## Sweet Potato Brownies

Use the centre of the tray in photo 4 for the top and the cut piece in photo 3 for crumb colour. Follow the six photographed chips with shallow raised faces and individual gloss. Reconstruct the four sides from the exposed crumb.

Use the lifted piece in Christina Frangipane’s June 24 reel for the square cut, height and chocolate distribution. Estimate a 60 mm square with a 23 mm crumb. Break the cut edges into small facets, retain a thin top crust and recess the chocolate into the surface. Scatter flakes of salt sparingly. Use rough cocoa crumb and tighter chocolate reflections.

## Glazed Apple Fritters

Run `fritter.py` with the original portrait photo 5 and a clean output folder. Pass that folder to `finish.py` so the intermediate GLB and its `icing.npy` gloss map stay together. The handheld reference guides the cooler icing colour and the highlights where glaze collects in folds.

Trace the right-hand fritter in the middle row of photo 5. Use photos 1–4 for the folded sides and estimate a 90 mm width and 35 mm crown. Keep the exposed apple pockets, uneven lobes and pale glaze bead. Project only the pastry onto the facets. Give the glaze a tighter reflection than the base. Reconstruct the hidden underside with an inset, toasted foot. Keep the web guide points on the edge, centre and apple pieces.

## Brown Butter Banana Cookie

Build a whole, hand-scooped cookie for the second slot in Crumb & Co. Use the first screenshot for its outline and the fourth for scale. Use the second for the low shoulder and raised centre. The third, fifth and sixth show how chocolate, salt and moist crumb meet. Keep the cookie intact, with the interior visible only through fissures.

## Shape and material

- Start at about 85 mm across and 18 mm high. These dimensions are estimates from the hand-held views. Use an uneven perimeter, a flat baked base and several narrow chamfers leading to a caramelised rim.
- Construct the crown from irregular raised plates. Branch the seams, varying their depth and width. Use flat triangles and angled transitions throughout. Recalculate outward normals and add weighted normals for crisp faces. Avoid smooth primitives, subdivision and NURBS.
- Aim for photographic realism at the size of the recipe page. Layer toasted ridges, moist recesses, small pores and granular almond crumb at different scales. Keep the centre golden and the edges amber.
- Embed 7–11 visible chocolate pieces at varied depths. Mix softened tips, broken chunks and glossy pools. Let the surrounding dough cover parts of their edges. Scatter small translucent salt crystals unevenly.
- Use dielectric Principled materials with distinct roughness, procedural variation and micro-bump. Keep dough comparatively matte, chocolate glossy and salt bright. Use a neutral three-point Cycles rig with warm highlights.

## Delivery and review

Keep dimensions, seed and resolution together in a repeatable Blender Python script. Separate dough, chocolate, salt and studio in named collections. Save a detailed editable master and derive a lighter web mesh with baked surface detail. Preserve the other five models, carousel, hover, recipe rotation, thumbnails and ingredient pins. Check the whole silhouette and close-up in Cycles and the browser, including phone scale. Prefer a smaller download where additional faces are invisible.
