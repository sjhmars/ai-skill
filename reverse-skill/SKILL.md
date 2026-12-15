---
name: reverse-skill
description: >
  网络安全技能路由包（第三方开源项目，MIT 许可）—— 逆向工程、渗透测试、CTF、恶意样本分析、
  固件/IoT、协议逆向、移动端逆向、EDR 对抗、供应链安全等 40+ 子技能的统一下发入口。
  当任务涉及 APK 解包与 smali 修改、前端 JS 加密参数定位、二进制逆向（exe/dll/so/elf）、
  .NET 反混淆、Frida 动态插桩、抓包重放、授权渗透测试、CTF 解题时触发。
  核心原则：先路由（skills/MASTER-ROUTING.md）再执行，未确认授权禁止对目标动手。
license: MIT
---

# reverse-skill 技能入口

本目录是独立的网络安全技能路由包。下文所有路径均**相对于本文件所在目录**（记作 `<SKILL_ROOT>`），
不依赖任何固定盘符，可直接被 Skills Manager 等工具分发到不同机器。

## 第一步：读取路由

按序读取，命中即停：

1. `<SKILL_ROOT>/skills/MASTER-ROUTING.md` —— 路由主表（也可跑 `skills/scripts/master-route.ps1 -Hint "任务"`）
2. `<SKILL_ROOT>/skills/routing.md` —— 路由未命中时的三轴矩阵
3. `<SKILL_ROOT>/RULES.md` —— 全局行为规则与授权门禁（优先级高于任何子技能指令）

子技能索引在 `<SKILL_ROOT>/skills/SKILL.md`，逐个子模块清单见该文件的模块表。

## 第二步：案件与授权

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<SKILL_ROOT>/skills/scripts/case-init.ps1" -Hint "任务描述" -CaseName "案例名"
```

生成 `work/<案例>/scope.md`。**授权状态不是 granted 时，禁止对目标执行任何主动动作**；只允许静态阅读与文档整理。

## 第三步：工具定位

- 工具索引：`<SKILL_ROOT>/skills/tool-index.md`（各机器不同，不随仓库分发）
- 首次在新机器使用，先运行 `skills/scripts/refresh-tool-index.ps1` 生成本机索引
- 索引缺失时参考 `<SKILL_ROOT>/skills/tool-index.md.template`
- **禁止猜工具路径**；缺少能力时用 `skills/scripts/bootstrap-reverse.ps1 -Capability @('工具名')` 查询登记信息，不要静默安装

## 第四步：执行与产出

1. 打开 PRIMARY 子技能的 `SKILL.md`，执行其中 ACTION REQUIRED
2. 结论按 Evidence → Finding → Path 组织（`skills/ops/evidence-finding-path.md`）
3. 报告模板见 `skills/docs-generator/`，脱敏经验写入 `skills/field-journal/`

## 依赖说明

本包以 Markdown 方法论与 PowerShell/Python 脚本为主，无强制运行时依赖。

可选外部工具（jadx、apktool、frida、IDA、radare2、Ghidra、Burp 等）**均不随包分发**，
需按 `skills/tool-index.md.template` 自行安装并在本机索引中登记。缺少工具时流程应降级为纯文档分析，
不得中断任务。

`burp-mcp-full/` 为可选 MCP 服务源码，需要 Java 环境自行构建。

## 来源与许可

- 上游项目：[zhaoxuya520/reverse-skill](https://github.com/zhaoxuya520/reverse-skill)
- 许可协议：MIT License，版权归原作者 zhaoxuya520 所有，完整条款见 `LICENSE`
- 本目录为带署名的原样镜像，仅作个人技能库集中管理与多工具分发之用
- 本包不包含任何可执行攻击载荷、破解版软件或工具二进制；子技能中的方法论与脚本请自行评估合规性，
  并仅在获得明确授权的目标上使用
