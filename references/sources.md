# Blender sources by topic

Use this index when a modeling decision needs more evidence. Check the closest source’s assumptions and version. The guide adapts these methods. Test them on the actual asset before relying on them.

## Production and verification

- **Shape, topology and surface** · [Bevel modifier](https://docs.blender.org/manual/en/2.93/modeling/modifiers/generate/bevel.html)
- **Plan and audit topology** · [Blender's remeshing guidance](https://docs.blender.org/manual/en/4.5/modeling/meshes/retopology.html) · [Jacob Ovrick on bends and reducing finger rows](https://80.lv/articles/creating-characters-for-animation-001agt) · [DON'T NOD on matching facial loops to landmarks](https://80.lv/articles/don-t-nod-s-banishers-character-art-workflows-digital-outfits-creation)
- **Build connected patches** · [grid fill](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/face/grid_fill.html)
- **Test the editable source** · [Optimal Display](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/subdivision_surface.html?highlight=subdivision+surface) · [Blender Studio’s expression tests](https://studio.blender.org/training/stylized-character-workflow/5da05942e2e7bac4cc81bd5a/)
- **Judge a region before moving on** · [Comparing silhouettes, moving light and alternate sculpts](https://80.lv/articles/working-at-facial-details-of-the-game-characters)
- **Compare versions without revealing their order** · [@harddeluxe’s comparison](https://x.com/harddeluxe/status/2133211511032332474/photo/4)
- **Compare clay and wireframe** · [Subdivision fairness on regular cages](https://multires.caltech.edu/pubs/fairsubd.pdf)
- **Diagnose a visible break** · [apparent source size](https://www.pbr-book.org/4ed/Light_Sources/Area_Lights)
- **Soften a local transition** · [Surface continuity and curvature](https://help.autodesk.com/cloudhelp/2027/ENU/Alias-Video-Tutorials/files/essential-concepts/continuity-g0-g1-g2-g3.html) · [spline surface](https://pages.mtu.edu/~shene/COURSES/cs3621/NOTES/spline/B-spline/bspline-mv-ctlpt.html) · [constrained fairing](https://doc.cgal.org/6.1.3/Polygon_mesh_processing/group__PMP__meshing__grp.html) · [Biharmonic deformation and displacement smoothing](https://libigl.github.io/tutorial/#biharmonic-deformation) · [quintic fade](https://developer.nvidia.com/gpugems/gpugems/part-i-natural-effects/chapter-5-implementing-improved-perlin-noise)
- **Check for crossings and gaps** · [Blender BVH overlaps](https://docs.blender.org/api/current/mathutils.bvhtree.html) · [segment against triangle test](https://doi.org/10.1080/10867651.1997.10487468)

## Matching a drawing in 3D

- **Verify landmarks and contours** · [Mesh Avatar Studio’s grid check](https://github.com/shinshin86/mesh-avatar-studio/blob/main/docs/agent-guide.md)
- **Primary sources** · [0039P on intermediate contours](https://note.com/m_0039/n/nf54ef087c013) · [Byking on matching end views through a turn](https://note.com/byking_blog/n/nda507ccb6e82) · [Arc System Works on feature depth, slides 33–39 and 50–56](https://docswell.com/s/ASW_Academy/5D2VY6-GG-Modeling) · [camera manual](https://docs.blender.org/manual/en/3.0/render/cameras.html) · [background API](https://docs.blender.org/api/main/bpy.types.CameraBackgroundImage.html) · [viewport shading API](https://docs.blender.org/api/5.2/bpy.types.View3DShading.html) · [Nealen et al. on detail-preserving curve edits (SIGGRAPH 2005)](https://igl.ethz.ch/projects/Laplacian-mesh-processing/sketch-mesh-editing/)

## Character build order

- **Character build order** · [Game character production examples](https://80.lv/articles/game-character-production-industry-standards) · [A concept-to-character breakdown](https://80.lv/articles/game-character-production-from-a-2d-concept) · [Blender Studio on production modeling order](https://studio.blender.org/tools/pipeline-overview/asset-creation/modeling)
- **Characters and layered forms** · [Blender Studio's stylized character workflow](https://studio.blender.org/training/stylized-character-workflow/) · [expression testing](https://studio.blender.org/training/stylized-character-workflow/chapter/5d384ecb3a9adc4a3852c172/) · [facial retopology planning](https://studio.blender.org/training/stylized-character-workflow/5e5407ec8faf011a381510d7/)
- **Pose and material response** · [stylized character posing and expression](https://80.lv/articles/the-allure-texturing-and-animating-stylized-characters) · [directional highlights and roughness](https://80.lv/articles/breakdown-gentle-girl-surrounded-by-flowers-in-3d) · [Blender's Principled controls](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html) · [stylized material design](https://80.lv/articles/the-allure-texturing-and-animating-stylized-characters)
- **Fitted clothing** · [Warp and weft bending stiffness](https://support.clo3d.com/hc/en-us/articles/115000483187-Adjust-Bending-Weft-Warp) · [stylized fold construction](https://80.lv/articles/001agt-sun-priest-sculpting-cloth-folds-and-texturing-skin) · [tension fan or compression group](https://80.lv/articles/tips-on-how-to-sculpt-clothes-folds-in-zbrush) · [Solidify](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/solidify.html) · [Shrinkwrap in Inside mode](https://docs.blender.org/manual/en/5.2/modeling/modifiers/deform/shrinkwrap.html) · [thickness on tight curves](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/solidify.html) · [graded reflection source](https://petapixel.com/how-to-create-gradients-of-light-product-photography/) · [glossy-only ray visibility](https://docs.blender.org/manual/en/latest/render/cycles/object_settings/object_data.html)

## Head structure and expression

- **Head structure and expression** · [stable landmarks](https://80.lv/articles/designing-a-one-million-dollar-portrait-of-dr-evil-in-3d) · [planar head blockout](https://80.lv/articles/forgotten-story-sculpting-stylized-characters) · [early eye and hair placement](https://80.lv/articles/002mrs-working-on-stylized-characters-with-christoph-schoch) · [place a globe or curved guide early](https://cgworld.jp/feature/201812-cgwcc01-ivr.html) · [Plan the loops for closure](https://area.autodesk.jp/column/tutorial/character_arpeggio/01_modeling/) · [Animation Mentor on gaze and facial poses](https://www.animationmentor.com/blog/facial-animation-101/) · [Watch the outer contour and moving highlights separately](https://cgworld.jp/feature/1511-modeling.html)
- **Ear construction** · [ear anatomy and orientation](https://www.proko.com/course-lesson/how-to-draw-ears-anatomy-and-structure) · [extruded silhouette](https://mmorley.hatenablog.com/entry/blendercharacter05)
- **Follow the jaw into the neck** · [turn upward toward the ear](https://www.proko.com/course-lesson/planes-and-forms-of-the-head/) · [carry an edge from chin toward ear](https://thundercloudstudio.artstation.com/blog/AgRyn/modeling-guide-to-face-topology) · [connect the underside, sides and nape to an open neck loop](https://hitoriwork.hatenadiary.jp/entry/2025/06/07/092411)
- **Mouth corners and cheeks** · [corner depth and cheek volume](https://hiroki-online.com/web/tutorial_index/CGW_lecture/html/4_Blend_Shape.html)
- **Anime-specific face construction** · [Arc System Works, slides 30–57](https://www.docswell.com/s/ASW_Academy/5D2VY6-GG-Modeling) · [production expression review](https://cgworld.jp/article/202312-cgw303-imml.html) · [camera-dependent correction](https://cgworld.jp/feature/202002-atsuc2019-03-2.html)
- **Anime expression and appeal** · [Wakasugi's expression critique](https://cgworld.jp/regular/202208-aidshukudai-46.html) · [Production review on Million Live](https://cgworld.jp/article/202312-cgw303-imml.html) · [Cygames' separation of expression shapes and offsets](https://logmi.jp/main/technology/326069) · [related facial movements](https://www.animationmentor.com/blog/tutorial-organic-facial-animation/) · [Studio angle reviews](https://cgworld.jp/special-feature/202611-lasengle.html)
- **Anime facial shading** · [Shader to RGB](https://docs.blender.org/manual/en/5.2/render/shader_nodes/color/shader_to_rgb.html) · [grouped tips](https://cgworld.jp/feature/201812-cgwcc01-ivr.html) · [Cygames on eye detail](https://game.watch.impress.co.jp/docs/kikaku/1366154.html) · [Lasengle on eye controls and turns](https://cgworld.jp/special-feature/202611-lasengle.html) · [Blender Normal Edit](https://docs.blender.org/manual/en/latest/modeling/modifiers/normals/normal_edit.html) · [directional face shadow threshold map](https://cgworld.jp/article/202306-hifirush01.html)

## Anime hair and highlights

- **Establish the haircut** · [Arc System Works](https://docswell.com/s/ASW_Academy/5D2VY6-GG-Modeling) · [hair origins](https://book.mynavi.jp/files/topics/59603_ext_90_0.pdf#page=13) · [layered construction](https://note.com/kimura_motoharu/n/n8f17804bf1ea) · [sheet construction](https://cgworld.jp/flashnews/202406-kensyouen.html) · [Follow the flow with the edges](https://3d.crdg.jp/tech/archives/844)
- **Group long hair before detailing** · [hierarchical groom controls](https://media.disneyanimation.com/uploads/production/publication_asset/175/asset/a13-kaur.pdf)
- **Separate form lighting from linework** · [Shin Megami Tensei V hair breakdown](https://cgworld.jp/article/2203-283megaten5.html) · [Guilty Gear Xrd on inner lines](https://media.gdcvault.com/gdc2015/presentations/Motomura_Junya_GuiltyGearXrd.pdf#page=24) · [Arc System Works on line weight](https://www.docswell.com/s/ASW_Academy/5LVY67-GG-Toonline-Eng)
- **Light the hair at render time** · [smooth tangent field](https://mooatoon.com/en/docs/Tutorial/AddStylizedHairHighlights) · [strand coordinate](https://cgworld.jp/feature/201801-cgw233T2-UE4.html) · [EEVEE’s node limits](https://docs.blender.org/manual/en/5.2/render/eevee/limitations/nodes_support.html) · [anisotropic glossy response](https://docs.blender.org/manual/en/5.2/render/shader_nodes/shader/glossy.html)

## Bust modeling and garment support

- **Establish the chest first** · [distinction between the pectoral and breast forms](https://80.lv/articles/female-character-production-guide) · [Fujikawa on concentric rows](https://note.com/j_fujikawa/n/n0075979ae1cb) · [Wiro on torso-to-arm topology](https://moridin.com/tutorials/wiro/female_body/index3.php)
- **Build the resting volume in sections** · [artistic form and motion](https://www.proko.com/course-lesson/how-to-draw-breasts-form-and-motion) · [common shape errors](https://www.proko.com/course-lesson/common-mistakes-of-drawing-breasts) · [position-dependent deformation](https://pmc.ncbi.nlm.nih.gov/articles/PMC4297751/)
- **Check the transitions** · [flow over the pectorals](https://www.proko.com/course-lesson/how-to-draw-breasts-form-and-motion)
- **Natural shape and garment support** · [Two cup designs compared for lift and gathering](https://pmc.ncbi.nlm.nih.gov/articles/PMC10002063/) · [Garment forces and gravity](https://ira.lib.polyu.edu.hk/handle/10397/86900) · [Fabric strain and body pressure maps](https://support.clo3d.com/hc/en-us/articles/360000436368-Garment-Fit-Maps)
- **Verify garment support** · [pose-dependent surface deformation](https://pmc.ncbi.nlm.nih.gov/articles/PMC4297751/) · [section comparisons across support conditions](https://pmc.ncbi.nlm.nih.gov/articles/PMC10002063/) · [artistic anatomy in motion](https://www.proko.com/course-lesson/how-to-draw-breasts-form-and-motion) · [Blender relative keys](https://docs.blender.org/manual/en/4.5/animation/shape_keys/introduction.html)
- **Anime-specific interpretation** · [game character workflow](https://cgworld.jp/feature/201812-cgwcc01-ivr.html)

## Arm modeling

- **Check the whole arm** · [carrying angle](https://pubmed.ncbi.nlm.nih.gov/16338730/)
- **Shoulder transitions** · [rear fold and shoulder blade plane](https://www.proko.com/course-lesson/how-to-draw-shoulder-muscles-form) · [compact smooth minimum](https://rodolphe-vaillant.fr/entry/173/distance-field-composition-and-blending) · [Gradient-based blending](https://webhome.cs.uvic.ca/~blob/publications/TOG_gradient-blend-final.pdf)
- **Shape the elbow and forearm** · [triceps tendon](https://www.proko.com/course-lesson/how-to-draw-triceps-anatomy-for-artists) · [Elbow landmarks in flexion](https://www.proko.com/course-lesson/landmarks-of-the-human-body/) · [forearm muscle groups](https://www.proko.com/course-lesson/how-to-draw-forearms-anatomy-for-artists/)
- **Verify the connection** · [Elbow loop layouts in Blender](https://signyamo.blog/3d_arm/)

## Hand modeling

- **Check anatomy against the pose** · [Relaxed hands from several directions](https://note.com/emoria_inc/n/nef944c86f1fd) · [Resting finger and wrist angles](https://pubmed.ncbi.nlm.nih.gov/24629871/) · [Hamilton and Dunsmuir on joint spacing](https://www.sciencedirect.com/science/article/abs/pii/S0266768102908223) · [Dan Ulrich’s hand study](https://commons.wikimedia.org/wiki/File:Hand_realistic_by_Dan_Ulrich_%28CC0%29.stl)
- **Establish proportions and joint centers** · [Hand measurements and landmarks](https://stacks.cdc.gov/view/cdc/201534/cdc_201534_DS1.pdf#page=5) · [hand anatomy for artists](https://anatomy4sculptors.com/blog/hand-anatomy-for-artists/) · [joint and web landmarks](https://www.proko.com/course-lesson/how-to-draw-hand-bones-anatomy-for-artists/) · [roots and gaps](https://courses.cs.washington.edu/courses/cse458/20au/content/projects/project1b/) · [palm pads](https://anatomy4sculptors.com/blog/realistic-hands-for-artists/)
- **Thumb, webs and gesture** · [thumb's oblique base and opposition](https://www.ouhsc.edu/bserdac/dthompso/web/namics/firstcmc.htm) · [first web changes shape with thumb position](https://pubmed.ncbi.nlm.nih.gov/39084025/)
- **Relaxed hands and joint relief** · [AnimSchool's posing lesson](https://blog.animschool.edu/2025/06/13/posing-hands-for-animation-2/) · [Proko's sculpting rhythms](https://www.proko.com/course-lesson/5-hand-rhythms-every-sculptor-should-know) · [Finger pads change with flexion](https://www.proko.com/course-lesson/how-to-draw-hands-details-for-realistic-hands/) · [Kamikaze Douga's hand breakdown](https://cgworld.jp/article/idolish7.html) · [delicate graphic hand](https://www.clipstudio.net/how-to-draw/archives/168111)
- **Fingertips and nails** · [Measured nail curvature varies by digit](https://pmc.ncbi.nlm.nih.gov/articles/PMC4659990/) · [nail anatomy](https://pubmed.ncbi.nlm.nih.gov/24079579/) · [plate thickness measurements](https://pubmed.ncbi.nlm.nih.gov/11301643/) · [Nail plate attachment and pale margin](https://anatomypubs.onlinelibrary.wiley.com/doi/full/10.1002/ar.22660) · [support loops transition](https://opensubdiv.org/docs/mod_notes.html)

## Legs, feet and footwear

- **Shape the seat and thigh junction** · [fold beneath the seat](https://www.proko.com/course-lesson/how-to-draw-butts)
- **Follow the leg from hip to heel** · [kneecap, femoral condyles and top of the tibia](https://www.proko.com/course-lesson/how-to-draw-legs-bone-anatomy-for-artists) · [variation in knee relief](https://80.lv/articles/female-character-production-guide) · [calf masses](https://www.proko.com/course-lesson/how-to-draw-the-calf-anatomy-for-artists)
- **Block the ankle and foot** · [plantar pads and bony landmarks](https://www.proko.com/course-lesson/how-to-draw-feet) · [quad grid](https://docs.blender.org/manual/en/5.0/modeling/meshes/editing/face/grid_fill.html)
- **Fit the footwear** · [heel seat, ball position, pitch and toe box](https://standards.ieee.org/wp-content/uploads/import/governance/iccom/3DBP-Personalized_Digital_Last-Mass_Customization.pdf) · [Forefoot loading in high heels](https://pubmed.ncbi.nlm.nih.gov/10063777/)

## Build character motion

- **Animation and secondary motion** · [Blender weight-paint options](https://docs.blender.org/manual/en/5.3/sculpt_paint/weight_paint/tool_settings/options.html) · [cloth collision controls](https://docs.blender.org/manual/en/5.3/physics/cloth/settings/collisions.html) · [Position Based Dynamics](https://diglib.eg.org/items/deb0a7a1-2ddf-496f-889a-fe0df1feeb73)
- **Check character identity in motion** · [Character Studio examples](https://openai.com/index/next-generation-game-development/#skye-and-the-island)
- **Test combined expressions and motion** · [frame-by-frame review](https://github.com/JohnHeibel/ClaudeAnimationBase/blob/main/ANIMATION_GUIDE.md)

## Skinning and corrective deformation

- **Skinning and corrective deformation** · [Blender Studio rigging guide](https://studio.blender.org/tools/artist-guide/asset-creation/rigging)
- **Make a short range-of-motion action** · [Stephanie Wagner’s short deformation exercises](https://www.riggingdojo.com/2017/05/08/get-know-stephanie-wagner-rigging-td-mpc/) · [swing and axial twist](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-CharacterAnimation/files/GUID-2AB6C4C3-75AC-4094-A65C-C232739AFB30.htm)
- **Review a raised leg from both sides** · [Kiel Figgins’ skinning walkthrough](https://www.3dfiggins.com/writeups/paintingWeights/) · [Niko Mäkelä’s topology diagrams and comparison on pages 6–9](https://cgmascot.com/assets/doc/ModelingForAnimation.pdf#page=6)
- **Choose the smallest effective correction** · [Coarse skin weights before smoothing](https://www.riggingdojo.com/2017/05/08/get-know-stephanie-wagner-rigging-td-mpc/) · [paint the transition](https://studio.blender.org/training/blender-fundamentals-45-lts/blender_4-5_lts_rigging_weight-painting/) · [a local helper joint](https://www.3dfiggins.com/writeups/corrective/) · [relative bone motion to drive the correction](https://dev.epicgames.com/documentation/en-us/unreal-engine/pose-driver-in-unreal-engine) · [Blender Studio’s pose shape key workflow](https://studio.blender.org/tools/addons/pose_shape_keys)

## Pelvis, hip sockets and upper thighs

- **Locate the pivots first** · [Stefan Henry-Biskup’s joint placement guide, especially Creating the Pelvis and The Knee](https://www.gamedeveloper.com/art/anatomically-correct-character-modeling) · [taekwondo kick research](https://pmc.ncbi.nlm.nih.gov/articles/PMC4763851/) · [a study of high leg swings in dance](https://pubmed.ncbi.nlm.nih.gov/21703090/)
- **Weight the surface in regions** · [Autodesk’s hip lesson, especially about 4:10 onward](https://forums.autodesk.com/t5/community-blog-m-e-english/skinning-a-character-in-3ds-max-part-5-hips/ba-p/13893110) · [Autodesk video at 4:10](https://www.youtube.com/watch?v=eXWPHuk_ZQY&t=250s) · [Blender’s weight painting tools](https://studio.blender.org/training/blender-fundamentals-45-lts/blender_4-5_lts_rigging_weight-painting/)
- **Add a correction for a repeatable fault** · [Kiel Figgins’ corrective joint examples](https://www.3dfiggins.com/writeups/corrective/) · [Sol Brennan’s game rigging examples](https://sol-g-brennan.medium.com/rigging-tips-methods-for-extra-character-deformation-in-game-dev-e4c0e89e7b00) · [Blender Transformation constraint](https://docs.blender.org/manual/en/latest/animation/constraints/transform/transformation.html) · [Blender Studio’s Pose Shape Keys workflow](https://studio.blender.org/tools/addons/pose_shape_keys)
- **Evaluate a rigging reference** · [Rain Rig (CC) by Blender Foundation](https://studio.blender.org/characters/rain/)
- **Extended Blender tutorial** · [Epistemic Gnomes’ six-part series on the pelvis and thighs](https://blenderartists.org/t/pelvis-region-rig-tutorial-complex-joint-hips-thigh-bones/1404289) · [Part 1 on helper bones](https://www.youtube.com/watch?v=yNA5E6a_1nw)

## Fitting and finishing parts

- **Register before editing** · [Open3D's ICP overview](https://www.open3d.org/docs/release/tutorial/pipelines/icp_registration.html)
- **Choose a repair by defect** · [Blender retopology guidance](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html)
- **Transfer surface detail** · [Cycles baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html) · [glTF materials](https://docs.blender.org/manual/en/5.2/addons/scene_gltf2.html)
- **Check textures through a bend** · [OpenAI on testing texture deformation](https://openai.com/index/next-generation-game-development/#d-characters)
- **Fit a detail to a curved surface** · [Arc System Works, slides 48-51](https://www.docswell.com/s/ASW_Academy/5LVY67-GG-Toonline-Eng) · [backface culling for Camera and Shadow](https://docs.blender.org/manual/en/5.2/render/eevee/material_settings.html)
- **Fit a rigid accessory** · [fit a local tangent plane](https://pointclouds.org/documentation/tutorials/normal_estimation.html) · [low-order height fit](https://doc.cgal.org/latest/Jet_fitting_3/index.html) · [BVH overlap](https://docs.blender.org/api/current/mathutils.bvhtree.html)
- **Rigid and deforming parts** · [Data Transfer](https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html)
