# 资源文件目录

此目录用于存放ADB Assistant的资源文件。

## 图标文件

可以添加以下图标文件以改善应用外观：

### Windows
- `icon.ico` - 应用程序图标

### macOS
- `icon.icns` - 应用程序图标

### Linux
- `icon.png` - 应用程序图标

## 其他资源

- `splash.png` - 启动画面（可选）
- `logo.png` - 应用程序logo
- 其他图片资源

## 默认图标

如果没有图标文件，应用程序将使用系统默认图标。

## 图标制作建议

1. 尺寸：至少256x256像素
2. 格式：透明背景PNG
3. 颜色：建议使用Android绿色 (#3DDC84) 或ADB橙色 (#F57C00)

## 转换工具

可以使用以下工具创建图标：

- **ICO**: https://convertio.co/zh/png-ico/
- **ICNS**: https://cloudconvert.com/png-to-icns
- 或使用命令行工具:
  ```bash
  # 安装ImageMagick
  brew install imagemagick  # macOS
  apt install imagemagick   # Ubuntu
  
  # 转换PNG到ICO
  convert icon.png -resize 256x256 icon.ico
  
  # 转换PNG到ICNS (需要sips，仅macOS)
  sips -s format icns icon.png --out icon.icns
  ```
