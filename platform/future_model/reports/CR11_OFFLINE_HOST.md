# CR11 当前主机的离线运行证据

当前执行环境为 Linux x86_64，Node v24.22.1。可执行文件路径中未找到 Swift、xcodebuild、xcrun 或 jsc，系统动态库列表也未找到 JavaScriptCore。本轮能够验证内置 JavaScript 资源的构建一致性与离线行为。

- `npm --prefix platform/apple ci --ignore-scripts` 使用锁定依赖完成。
- `npm --prefix platform/apple test` 的内置包一致性检查及三个离线用例通过。覆盖硬约束判断、草稿更正后的结果失效、导入后的重新确认及移除远端回执。
- 内置包为 224,368 字节，SHA-256 为 `d1c2d9bae27b7f1d0b320da8d8320258488cff59f4425aa93d3c5dd7db0a4621`。一次 Linux 测试命令用时约 0.46 秒，子进程最大 RSS 为 45,412 KiB。该数值覆盖命令及构建检查，不能作为移动设备运行测量。

[原生客户端说明](../../apple/README.md) 记载的以往 Linux Swift 与 JavaScriptCoreGTK 验证属于另一环境。当前共享 Swift 客户端仍使用 v0.8 协议，近期 Web 阶段审计及候选略过尚未在 Apple 客户端验证。Apple SDK 构建、签名安装、离线启动、前后台切换和真机资源测量均需具备授权设备的 Apple 环境。本轮新增费用为零。
