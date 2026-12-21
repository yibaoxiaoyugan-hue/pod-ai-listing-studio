"""Bounded, aspect-preserving placement on preconfigured front-facing blanks."""
from PIL import Image, ImageChops, ImageOps, ImageFilter, ImageStat
from functools import lru_cache
from io import BytesIO
from catalog import ASSETS

# centre x/y and maximum width/height as a fraction of the photographed blank
AREA={"tote":(.498,.693,.416,.392),"pack":(.497,.730,.392,.302),"tee":(.5,.427,.374,.385)}
LANCZOS=Image.Resampling.LANCZOS

@lru_cache(maxsize=3)
def blank(product):
    if product not in AREA: raise ValueError("未知商品模板")
    return Image.open(ASSETS/(product+'.png')).convert("RGB")

def compose(path,product,scale=1.):
    base=blank(product).copy()
    w,h=base.size
    cx,cy,fw,fh=AREA[product]
    with Image.open(path) as source: ink=source.convert('RGBA')
    bounds=ink.getchannel('A').getbbox()
    if not bounds: raise ValueError("图案没有可见像素")
    ink=ImageOps.contain(ink.crop(bounds),(round(fw*w*scale),round(fh*h*scale)),LANCZOS)
    x,y=round(cx*w-ink.width/2),round(cy*h-ink.height/2)
    area=(x,y,x+ink.width,y+ink.height)
    fabric=base.crop(area)
    # Preserve hue. Transfer local textile contrast and soft shadows to the ink.
    gray=fabric.convert("L")
    weave=ImageChops.subtract(gray,gray.filter(ImageFilter.GaussianBlur(5)),scale=1.5,offset=128)
    shade=gray.point(lambda v:min(255,140+v*.47))
    rgb=ImageChops.multiply(ink.convert("RGB"),shade.convert("RGB"))
    rgb=ImageChops.add(rgb,weave.convert('RGB'),offset=-128)
    base.paste(Image.blend(rgb,fabric,.045),area,ink.getchannel("A"))
    return base

def render(path,product,dst,scale):
    im=compose(path,product,scale).resize((2000,2000),LANCZOS)
    # Clean near-white pixels outside the print region; do not clear light ink.
    mask=im.convert('L').point(lambda x:255 if x>=249 else 0)
    cx,cy,w,h=AREA[product]
    mask.paste(0,tuple(round(v*2000) for v in (cx-w*.56,cy-h*.56,cx+w*.56,cy+h*.56)))
    im.paste((255,255,255),mask=mask)
    im.save(dst,'PNG',compress_level=3)
    return verify_print(path,product,dst,scale)

def info(path):
    with Image.open(path) as img:
        w,h=img.size
        white=all(img.getpixel((x,y))[:3]==(255,255,255) for x in (0,w-1) for y in (0,h-1))
        box=img.convert("L").point(lambda v:255 if v<232 else 0).getbbox()
        pct=max((box[2]-box[0])/w,(box[3]-box[1])/h)*100 if box else 0
    return dict(width=w,height=h,white=white,occupancy=round(pct,1))

def verify_print(path,product,dst,scale):
    """Compare the saved PNG to a flat reference independently of the texture pass."""
    template=blank(product)
    with Image.open(dst) as image:
        if image.size != (2000,2000): return "商品图片尺寸与模板不符"
        output=image.convert('RGB').resize(template.size,LANCZOS)
    with Image.open(path) as file:
        src=file.convert('RGBA')
    src=src.crop(src.getchannel('A').getbbox())
    cx,cy,fw,fh=AREA[product]
    w,h=template.size
    ratio=min(round(w*fw*scale)/src.width,round(h*fh*scale)/src.height)
    dims=(max(1,round(src.width*ratio)),max(1,round(src.height*ratio)))
    ref=src.resize(dims,LANCZOS)
    origin=(round(cx*w-ref.width/2),round(cy*h-ref.height/2))
    flat=template.copy()
    flat.paste(ref,origin,ref)
    mask=Image.new("L",template.size,0)
    mask.paste(ref.getchannel("A").point(lambda x:255 if x>=40 else 0),origin)
    if not mask.getbbox(): return "印花过于透明或缺失"
    def error(img):
        return sum(ImageStat.Stat(ImageChops.difference(img,flat),mask).mean)/3
    if error(output)>max(26,error(template)*.40):
        return "合成结果与原图案的颜色或位置不符，请核对印花"
    if error(template)>10 and not ImageChops.difference(output,template).getbbox():
        return "商品图中未检测到印花"
    return ""

@lru_cache(maxsize=120)
def preview(path,product,size):
    im=compose(path,product)
    if size!='lg': im.thumbnail((790,790),LANCZOS)
    stream=BytesIO()
    im.save(stream,'JPEG',quality=94,subsampling=0)
    return stream.getvalue()

@lru_cache(maxsize=128)
def thumb(path,version=""):
    with Image.open(path) as im:
        im.thumbnail((384,384),LANCZOS)
        stream=BytesIO()
        im.save(stream,"PNG",compress_level=3)
        return stream.getvalue()
