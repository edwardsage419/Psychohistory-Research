# Psychohistory 原生客户端 v0.9

`Psychohistory.xcodeproj` 提供同一套 SwiftUI 界面的 macOS 14 及 iOS 17 应用。启动后可以直接在「本机决策」写下原文，核对候选及来源，补充方案、底线、目标、期限和区间，查看可行性、待核实问题和方法明细。更正或补充已确认资料会撤下之前的计算，重新确认后才能复算。

## 在设备上使用

1. 用 Xcode 16 或更新版本打开 `Psychohistory.xcodeproj`，选择 `Psychohistory` 及目标设备。「本机决策」可以在飞行模式下使用。iPhone 安装需要使用者在自己的 Apple 环境配置签名。
2. 例如输入「我该留在虚构岗位甲，还是接受虚构岗位乙？每周最多到岗两天。」采用原文片段后，补充有依据的各方案到岗天数、比较目标和最晚决定时间。确认本次计算范围后查看通过或违反底线的原因。
3. 「导出草稿」可把结构化资料写到用户主动选择的位置。JSON 包含个人决策资料，请保存在受控位置。应用、移动 PWA 与桌面工作台可通过 v0.5 结构化决策合同手动交换草稿。导入创建新草稿，需要重新核对完整的资料、情景、时间范围和权重。临时对话、原文补充、输入摘要、历史记录、凭据和授权各有自己的范围。交换文件只携带结构化资料及其来源文本。

本机使用 JavaScriptCore 和系统 SHA-256，复用移动端离线引擎的 v0.5 状态合同与方法注册表。语言入口覆盖既有移动规则与短答追问，其他表达可填写明确的结构化条件。可运行的方法依赖当前资料，未定数值保留未知。应用代码在本机路径中只加载随安装包内置的程序，数据作为文本读取。切到后台会清除内存中的草稿。长期历史、实际行动、结果复盘、授权和备份走共享工作台。

## 共享工作台

在 Mac 启动 [本地工作台](../future_model/README.md)，然后使用「共享工作台」标签页。Mac 默认使用 `http://127.0.0.1:8765`，输入工作台数据目录中的令牌并主动连接。工作台和 Mac 客户端可以在互联网断开时通过环回继续运行。

iPhone 默认没有工作台地址。该路径接受使用者配置的专用 IPv4 HTTPS 服务和系统信任的 TLS 证书。工作台默认绑定主机环回。局域网接入、TLS 配置、设备签名和分发由使用者在受控环境验证。手机在断开共享工作台连接后可以继续本机决策。

共享客户端保持 `/api/v8/decisions` 和 `0.8.0` 传输合同。事务使用服务端分配的会话与实例标识及当前修订。局部结果仅在授权代次与依赖摘要相符时显示。记录选择和条件计划需要用户确认。客户端的令牌和临时对话只保存在内存中，URL 会话禁用 Cookie、持久缓存与重定向。后台清理会尽力结束服务端会话，服务端有效期负责剩余清理。

## 构建与复验

Xcode 使用随 Swift 包提供的预构建引擎资源。修改共享移动模块后，使用锁定的构建工具重建并校验内置版本。esbuild 仅用于研发时打包。

```bash
npm --prefix platform/apple ci --ignore-scripts
npm --prefix platform/apple run bundle
npm --prefix platform/apple test
swift test --package-path platform/apple
```

Node 测试以没有网络或浏览器 API 的上下文运行真实内置资源，核对候选确认、硬约束、原文补充、失效与重新导入。用相同的已确认状态复算时，打包入口和浏览器入口返回一致的输入摘要和可行性。在 Linux x86_64 上另用 JavaScriptCoreGTK 2.52.6 执行 `jsc platform/apple/tests/jsc-smoke.js`，通过使用测试摘要的离线生命周期烟测。

Swift 6.2.1 在 Linux x86_64 运行 6 项可移植 XCTest。真实环回用例需要设置 `PH_APPLE_LOOPBACK_TEST_URL` 和 `PH_APPLE_LOOPBACK_TEST_TOKEN`。请使用临时工作台数据目录，测试结束后清理。用例检查启动、核对、局部结果、拒绝旧修订与会话清理。SwiftUI 源文件通过 Linux Swift 语法解析。Apple SDK 编译、Swift 到 Apple JavaScriptCore/CryptoKit 用例、模拟器与实体设备验收仍待在 Apple 环境执行。

```bash
xcodebuild -project platform/apple/Psychohistory.xcodeproj -scheme Psychohistory -destination 'platform=macOS' build
xcodebuild -project platform/apple/Psychohistory.xcodeproj -scheme Psychohistory -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build
```

实体设备需检查首次离线启动、手动选定文件的导入与导出、中文证据核对、断网和前后台切换、可访问性及工作台私有连接。应用包签名、安装及分发的验证状态以实体设备记录为准。
