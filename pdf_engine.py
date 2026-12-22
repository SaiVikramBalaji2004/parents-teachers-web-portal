"""Small PDF writer with optional TrueType embedding and Unicode text mapping."""
import os
import struct
import zlib
from pathlib import Path

def font_path():
    candidates=[os.environ.get("PORTAL_PDF_FONT"),
                "C:/Windows/Fonts/segoeui.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/Library/Fonts/Arial.ttf"]
    return next((Path(p) for p in candidates if p and Path(p).is_file()),None)

class TrueType:
    def __init__(self,path):
        self.data=path.read_bytes()
        self.tables={}
        for i in range(self.u16(4)):
            tag,_,offset,length=struct.unpack_from(">4sIII",self.data,12+16*i)
            self.tables[tag.decode("ascii")]=(offset,length)
        head=self.tables["head"][0]
        self.units=self.u16(head+18)
        self.bbox=[self.i16(head+i) for i in (36,38,40,42)]
        hhea=self.tables["hhea"][0]
        self.ascent,self.descent=self.i16(hhea+4),self.i16(hhea+6)
        self.nmetrics=self.u16(hhea+34)
        cmap=self.tables["cmap"][0]
        choices=[]
        for i in range(self.u16(cmap+2)):
            platform,encoding,offset=struct.unpack_from(">HHI",self.data,cmap+4+8*i)
            base=cmap+offset
            fmt=self.u16(base)
            if fmt in (4,12) and platform in (0,3):
                choices.append((fmt==12,platform==3,base,fmt))
        _,_,self.cmap,self.fmt=max(choices)
    def u16(self,o): return struct.unpack_from(">H",self.data,o)[0]
    def i16(self,o): return struct.unpack_from(">h",self.data,o)[0]
    def u32(self,o): return struct.unpack_from(">I",self.data,o)[0]
    def glyph(self,cp):
        b=self.cmap
        if self.fmt==12:
            for i in range(self.u32(b+12)):
                start,end,g=struct.unpack_from(">III",self.data,b+16+12*i)
                if start<=cp<=end: return g+cp-start
            return 0
        if cp>65535: return 0
        n=self.u16(b+6)//2
        ends=b+14
        starts=ends+2*n+2
        deltas=starts+2*n
        ranges=deltas+2*n
        for i in range(n):
            if self.u16(starts+2*i)<=cp<=self.u16(ends+2*i):
                delta=self.i16(deltas+2*i)
                offset=self.u16(ranges+2*i)
                if not offset: return (cp+delta)&65535
                g=self.u16(ranges+2*i+offset+2*(cp-self.u16(starts+2*i)))
                return (g+delta)&65535 if g else 0
        return 0
    def width(self,g):
        return round(self.u16(self.tables["hmtx"][0]+4*min(g,self.nmetrics-1))*1000/self.units)
    def scale(self,n): return round(n*1000/self.units)

class PDF:
    def __init__(self):
        self.pages=[]
        self.chars={}
        self.font=None
        path=font_path()
        if path:
            try: self.font=TrueType(path)
            except (ValueError,KeyError,struct.error): pass
    def page(self):
        self.pages.append([])
    def rect(self,x,y,w,h,color):
        self.pages[-1].append(f"{color} rg {x} {y} {w} {h} re f")
    def text(self,x,y,size,value,color="0.10 0.19 0.28"):
        value=str(value).replace("\n"," ").replace("\r"," ")
        if self.font:
            encoded=[]
            for ch in value:
                if ch not in self.chars: self.chars[ch]=len(self.chars)+1
                encoded.append(f"{self.chars[ch]:04X}")
            token="<"+"".join(encoded)+">"
        else:
            token="<"+value.encode("cp1252","replace").hex()+">"
        self.pages[-1].append(f"BT /F1 {size} Tf {color} rg 1 0 0 1 {x} {y} Tm {token} Tj ET")
    def width(self,value,size):
        if self.font:
            return sum(self.font.width(self.font.glyph(ord(ch))) for ch in value)*size/1000
        return len(value)*size*.53
    def wrap(self,value,size,max_width):
        result=[]
        for para in str(value).splitlines() or [""]:
            line=""
            for word in para.split():
                candidate=(line+" "+word).strip()
                if line and self.width(candidate,size)>max_width:
                    result.append(line); line=""
                while self.width(word,size)>max_width and len(word)>1:
                    cut=max(1,int(len(word)*max_width/self.width(word,size)))
                    result.append(word[:cut]); word=word[cut:]
                line=(line+" "+word).strip()
            result.append(line)
        return result
    def build(self):
        objects=[]
        def add(data):
            objects.append(data if isinstance(data,bytes) else data.encode("ascii"))
            return len(objects)
        def stream(data,extra=""):
            compressed=zlib.compress(data)
            return add(f"<< /Length {len(compressed)} /Filter /FlateDecode {extra} >>\nstream\n".encode()+compressed+b"\nendstream")
        add("<< /Type /Catalog /Pages 2 0 R >>"); add("")
        if self.font and self.chars:
            f=self.font
            gids=[0]+[f.glyph(ord(ch)) for ch in self.chars]
            fontfile=stream(f.data,f"/Length1 {len(f.data)}")
            bbox=" ".join(str(f.scale(v)) for v in f.bbox)
            descriptor=add(f"<< /Type /FontDescriptor /FontName /PortalSans /Flags 32 /FontBBox [{bbox}] /ItalicAngle 0 /Ascent {f.scale(f.ascent)} /Descent {f.scale(f.descent)} /CapHeight {f.scale(f.ascent)} /StemV 80 /FontFile2 {fontfile} 0 R >>")
            mapping=stream(b"".join(struct.pack(">H",g) for g in gids))
            widths=" ".join(str(f.width(g)) for g in gids[1:])
            cid=add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /PortalSans /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {descriptor} 0 R /CIDToGIDMap {mapping} 0 R /W [1 [{widths}]] >>")
            entries=[f"<{cidnum:04X}> <{ch.encode('utf-16-be').hex().upper()}>" for ch,cidnum in self.chars.items()]
            cmap=["/CIDInit /ProcSet findresource begin","12 dict begin begincmap",
                  "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
                  "/CMapName /PortalUnicode def /CMapType 2 def",
                  "1 begincodespacerange <0000> <FFFF> endcodespacerange"]
            for i in range(0,len(entries),100):
                chunk=entries[i:i+100]
                cmap.extend([f"{len(chunk)} beginbfchar",*chunk,"endbfchar"])
            cmap.append("endcmap CMapName currentdict /CMap defineresource pop end end")
            unicode=stream("\n".join(cmap).encode())
            font=add(f"<< /Type /Font /Subtype /Type0 /BaseFont /PortalSans /Encoding /Identity-H /DescendantFonts [{cid} 0 R] /ToUnicode {unicode} 0 R >>")
        else:
            font=add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        ids=[]
        for commands in self.pages:
            content=stream("\n".join(commands).encode())
            ids.append(add(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>"))
        objects[1]=f"<< /Type /Pages /Count {len(ids)} /Kids [{' '.join(str(i)+' 0 R' for i in ids)}] >>".encode()
        out=bytearray(b"%PDF-1.4\n"); offsets=[0]
        for i,obj in enumerate(objects,1):
            offsets.append(len(out)); out.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
        xref=len(out)
        out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
        for offset in offsets[1:]: out.extend(f"{offset:010d} 00000 n \n".encode())
        out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
        return bytes(out)
