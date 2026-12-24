# 折射装置的源结构与历史计划

当前装置由 `src/phybench/tasks/refraction/isaac_scene.py` 程序化构建，本目录保存可审阅 USD 部件。早期曾计划以 `refraction_apparatus.blend` 为源并导出 `refraction_apparatus.usd`；这两个文件不是现有运行依赖，不要求创建 Blender 工程才能重建。

历史部件根节点 `/RefractionApparatus` 的稳定语义包括 `Bench`（光学平台）、`Protractor`（量角器）、`MediumBlock`（介质块）、`LaserMount`（激光支架）、`NormalMarker`（法线标记）。若重新制作人工模型，角度数字应导为网格；动态入射、反射、透射及鬼影光线由 Isaac 插件根据显示状态生成，不固化为静态真值。
