# AI4S-Experimenter Agent Studio

这个部署把所有已注册且提供 `studio.py`/`isaac_scene.py` 的实验插件组合成一个实时网页，
可在网页顶部切换实验（`make tasks` 列出全部实验）：

```text
浏览器 localhost:18098（SSH 加密转发）
  ├─ 左侧：模型对话与工具轨迹（OpenAI Responses 或 Anthropic Messages）
  └─ 右侧：同源代理的 NVIDIA WebRTC Viewer
                    │
                    ├─ TCP 49101（信令）
                    └─ UDP 47999（视频/输入）
                              │
                        Isaac Sim 6.0.1
                        本机控制口 49120
```

网页顶部显示各实验已注册的档位；重力 6.0 已支持 L1–L4。当前开发规范采用二维分级：已知/未知规律 × 理想/真实观测，成功仅由最终科学结果、提交有效性和预算决定，过程证据不作门控。L3 必须排除原基准模型重新估参后的解释，单纯参数偏移不算未知规律。尚未迁移的实验仍按各自注册协议运行。

难度属于会话编排与评测元数据，会写入完整轨迹，但不会进入模型的 system instructions、task prompt 或 function schemas；同一实验的已实现档位对模型保持同一公开合同。新旧协议由系统提示和结果界面分别处理，详见[实验规范](../../docs/experiment-spec.md)与[结果协议](../../docs/outcome-protocol.md)。

## 启停

```bash
cd <repository>
make studio
make studio-status
make studio-stop
```

`make studio` 会：

1. 从 `.secrets/studio.env` 读取访问令牌；首次启动会生成 64 位十六进制令牌；
2. 按 `.env` 里的 `ISAACSIM_HOST`（浏览器能访问到的服务器地址）构建 NVIDIA WebRTC 浏览器查看器；
3. 启动 Isaac 服务容器（`PHYBENCH_CONTAINER`，默认 `phybench-isaac`），加载自动发现的多任务实时场景；
4. 启动仅供反向代理访问的查看器，以及服务器本机 `8098` 上的认证网页；
5. 打印工作站 SSH 转发命令和可直接打开的本机登录 URL。

如果模型端点只能经本机隧道访问，可在启动时仅覆盖非密钥 URL；API key 仍从原有
只读 secret 文件加载：

```bash
PHYBENCH_OPENAI_BASE_URL=https://127.0.0.1:18443/openai/v1 make studio
```

启动脚本也会自动探测 `127.0.0.1:18443`；若该安全转发已存在，会自动使用它，否则
继续使用 `.secrets/openai.env` 中的端点。

网页不会显示 API key。所有写操作都要求有效会话 cookie 和自定义请求头；同一时间仅
允许一个模型轮次，以免多个会话争用同一个 Isaac 场景。`8098` 不对公网监听，登录
令牌和网页流量通过 SSH 加密转发；若要改为多人服务，应在它前面增加 HTTPS 和独立认证。

每个会话会实时写入 `runs/studio/<session>/trajectory.jsonl`。其中统一保存完整非密钥
Agent 输入、逐轮模型请求增量、公开 reasoning summary、function 调用与环境返回、视觉
文件校验和、最终回答和评分；`replay.html` 可离线逐事件播放。PNG 本体留在 `frames/`，
轨迹不复制 base64，也不保存私有/加密思维链。

## 运行时端口

| 端口 | 范围 | 用途 |
| --- | --- | --- |
| `8098/tcp` | `127.0.0.1` | Agent Studio 网页和 API |
| `18098/tcp` | 工作站 `127.0.0.1` | SSH 转发后的网页入口 |
| `49101/tcp` | 公网 | Isaac WebRTC 信令 |
| `47999/udp` | 公网 | Isaac WebRTC 媒体/交互 |
| `8213/tcp` | `127.0.0.1` | NVIDIA Viewer，由 Studio 代理 |
| `49120/tcp` | `127.0.0.1` | Isaac 场景控制 API |

排错时查看：

```bash
docker logs --tail 100 phybench-agent-studio
docker logs --tail 100 phybench-isaac
curl -fsS http://127.0.0.1:49120/health
```
