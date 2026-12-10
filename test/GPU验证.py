import torch

print("=== Mac MPS / GPU 检测 ===")
print(f"torch 版本: {torch.__version__}")
print(f"MPS 是否编译支持: {torch.backends.mps.is_built()}")
print(f"MPS 当前是否可用: {torch.backends.mps.is_available()}")
print(f"CUDA 是否可用: {torch.cuda.is_available()}")

if torch.backends.mps.is_available():
    print("\n✅ MPS 可用")
    try:
        cnt = torch.mps.device_count()
        print(f"MPS 设备数量：{cnt}")
        x = torch.randn(2, 3).to("mps")
        print("张量迁移 mps 测试成功")
        # 内存统计（需要较新版本 torch）
        alloc = torch.mps.current_allocated_memory()
        print(f"当前张量占用内存：{alloc / (1024**2):.2f} MB")
    except Exception as e:
        print(f"MPS 运行异常：{e}")

elif torch.backends.mps.is_built():
    print("\n⚠️ torch 带 MPS 编译支持，但当前设备/系统不允许使用")
    print("排查方向：Apple Silicon、macOS 版本、Python 架构、xcode 命令行工具")
else:
    print("\n❌ 当前安装的 torch 没有编译 MPS 支持")

if torch.cuda.is_available():
    print("\n✅ CUDA 可用（一般 Mac 不会走到这里）")
    for i in range(torch.cuda.device_count()):
        print(f"GPU {i}: {torch.cuda.get_device_name(i)}")
else:
    print("\n没有可用 CUDA")
