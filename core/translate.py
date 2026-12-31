import re,unicodedata
from pathlib import PureWindowsPath
# 每行从左到右为分组、中文名和别名。越靠前的分组优先。
words="""
配饰 发饰 髪飾り 髪飾 hairaccessory hairacc
配饰 发夹 ヘアピン 髪留め hairclip hair_clp hairpin
配饰 发带 ヘアバンド カチューシャ headband
配饰 眼镜 眼鏡 メガネ めがね glasses
配饰 耳环 耳坠 ピアス イヤリング earrings earring
配饰 项链 ネックレス necklace
配饰 帽子 帽 キャップ hat cap
配饰 耳机 ヘッドホン ヘッドフォン ヘドフォン ヘドホン headset headphone headphones earphones hs
配饰 镜片 レンズ lens lenses
配饰 镜框 フレーム eyeframe
配饰 麦克风 マイク microphone mic
配饰 徽章 バッジ ワッペン badge brooch
配饰 宝石 宝石 ジュエル jewelry gem crystal
配饰 手链 ブレスレット bracelet bangle
配饰 戒指 指輪 ゆびわ ring
配饰 腕带 リストバンド wristband
配饰 项圈 チョーカー choker
配饰 拉链 ファスナー チャック zipper zip
配饰 链条 チェーン chain chains
配饰 花边 フリル frill frills ruffle ruffles
配饰 围巾 マフラー scarf
配饰 面罩 マスク mask
配饰 背包 バックパック backpack
配饰 包 バッグ bag
配饰 角 つの ツノ horn horns
配饰 花朵 花 flower flowers
配饰 蝴蝶结 蝶結び bow
配饰 丝带 リボン ribbon ribbons
配饰 领带 ネクタイ tie necktie
配饰 领结 蝶ネクタイ bowtie
配饰 臂带 アームバンド
配饰 纽扣 ボタン button buttons
配饰 皮带 ベルト belt
配饰 金属 メタル metal
配饰 珍珠 パール pearl
配饰 皇冠 王冠 crown
配饰 装饰 飾り アクセサリー accessory accessories acc 饰
鞋袜 靴子 ブーツ boots boot
鞋袜 鞋跟 ヒール heel heels
鞋袜 高跟鞋 ハイヒール highheels
鞋袜 鞋带 靴紐 shoelace shoelaces
鞋袜 长筒袜 ニーソックス ニーハイ kneehighs
鞋袜 过膝袜 オーバーニー thighhigh thighhighs
鞋袜 鞋底 靴底 sole
鞋袜 鞋 靴 シューズ くつ shoe shoes
鞋袜 袜子 靴下 ソックス socks sock
鞋袜 丝袜 ストッキング タイツ パンスト stocking stockings tights
服装 手套 手袋 グローブ glove gloves
服装 吊带 サスペンダー
服装 上衣 上着 トップス top
服装 外套 コート ジャケット coat jacket
服装 衬衫 シャツ ブラウス shirt blouse
服装 内搭 インナー inner innertop
服装 水手服 セーラー服 セーラー sailor
服装 背心 ベスト vest
服装 制服 ユニフォーム uniform
服装 连帽衫 パーカー hoodie
服装 领口 襟 えり エリ collar
服装 袖口 袖先 カフス cuffs cuff
服装 腰带 腰帯 waistband
服装 紧身短裤 スパッツ spats
服装 裙摆 裾 すそ hem
服装 围裙 エプロン apron
服装 和服 着物 kimono
服装 浴衣 浴衣 yukata
服装 褶边 プリーツ pleats
服装 护甲 アーマー armor armour
服装 裙子 スカート skirt skrt
服装 底裤 パンツ 下着 ふんどし 胖次 panties underwear
服装 裤子 ズボン もんぺ pants trousers
服装 短裤 ショートパンツ shorts
服装 连衣裙 ワンピース ドレス dress
服装 袖子 袖 sleeves sleeve
服装 蕾丝 レース lace
服装 披风 マント cape
服装 衣服 服 衣装 衣裳 cloth clothes clothing costume outfit
眼部 眼眶 目元 目の周り
眼部 眼睫毛
眼部 眼球 eyeball eyeballs
眼部 眼皮 まぶた
眼部 眼白 白目 sclera eyewhite
眼部 睫毛 まつげ まつ毛 睫 まつげ毛 マツゲ lashes eyelash eyelashes
眼部 眉毛 眉 まゆ まゆげ マユ eyebrow eyebrows brow brows
眼部 瞳孔 瞳孔 pupil pupils
眼部 虹膜 虹彩 iris
眼部 瞳孔 瞳 ひとみ
眼部 眼部高光 eye_hi eyehi eyehighlight 目ハイライト 目光 瞳ハイライト
眼部 瞳孔高光 瞳光 irislight
眼部 瞳孔阴影 瞳影 eyeshadowmap
眼部 泪光 涙 なみだ tear tears
眼部 上睫毛 上まつげ upperlash
眼部 下睫毛 下まつげ lowerlash
眼部 眼影 アイシャドウ eyeshadow
眼部 眼线 アイライン eyeliner
眼部 眼睛 目 眼 eyes eye
口腔 口内 口中 口腔 口の中
口腔 牙齿 歯 牙 teeth tooth
口腔 舌头 舌 tongue
口腔 嘴 嘴唇 唇 口 lips mouth lip
头发 前发 前髪 前髮 前がみ bangs bang fringe fronthair
头发 短发 short髪hair ショートヘア shorthair
头发 长发 ロングヘア longhair
头发 头发阴影 髪影 hairshadow hair_shadow
头发 头发高光 髪ハイライト hairhighlight hair_highlight
头发 发尾 毛先
头发 发根 根元
头发 发束 髪束 毛束
头发 发辫 三つ編 みつあみ
头发 刘海碎发 触覚
头发 额发 前毛
头发 侧后发 横後
头发 发结 髪結び
头发 后发 後髪 後ろ髪 後ろ髮 髪後 backhair
头发 侧发 横髪 サイド sidehair
头发 鬓发 もみあげ もみ
头发 双马尾 ツインテール twintail twintails
头发 马尾 ポニーテール ポニー ponytail
头发 呆毛 アホ毛 ahoge
头发 发丝 細い毛
头发 辫子 三つ編み braid braids
头发 头发 髪の毛 髪 髮 ヘア hair 发
面部 脸 顔 颜 かお face
面部 脸部阴影 顔影 脸影 faceshadow face_shadow
面部 眼下红晕 赤面照れ
面部 额头 額 おでこ forehead
面部 面部贴花 頬染め cheek cheeks
面部 脸颊 ほっぺ
面部 汗水 汗 sweat
口腔 唇彩 リップ lipstick
口腔 上牙 上歯 上の歯
口腔 下牙 下歯 下の歯
口腔 虎牙 八重歯 fang fangs
面部 头 頭 head
面部 腮红 照れ 頬 赤面 チーク blush
面部 表情 expressions expression
面部 鼻 鼻子 nose
面部 耳朵 耳 ears ear
身体 隐藏身体 bodyhide
身体 身体 体 身 ボディ ボディー body
身体 皮肤 肌 素肌 skin
身体 脖子 首 うなじ neck
身体 手指 指 fingers finger
身体 指甲 爪 nail nails
身体 手 hand hands おてて
身体 上半身 上半身 上体 upperbody
身体 下半身 下半身 lowerbody
身体 躯干 胴体 胴 torso
身体 肩部 肩 shoulder shoulders
身体 手腕 手首 wrist wrists
身体 腰部 腰 waist
身体 膝盖 ひざ 膝 knee knees
身体 手肘 ひじ 肘 elbow elbows
身体 手臂扭转 腕捩
身体 手腕扭转 手捩
身体 手臂 腕 胳膊 arm arms
身体 腿 足 leg legs おみあし
身体 脚 脚
身体 脚部 foot feet
身体 腹部 腹 belly
特效 冰
特效 高光 ハイライト highlight highlights hightlight
特效 阴影 影 shadow shade
特效 轮廓线 輪郭線 エッジ outline edge
特效 特效 エフェクト effect fx
特效 发光 発光 光る 灯光 glow emission emissive light
特效 反光 反射 reflection specular
特效 渐变 グラデーション gradient
特效 纹理贴图 テクスチャ texture
特效 环境贴图 スフィア sphere sph spa
特效 透明层 半透明 translucency
特效 亮片 キラキラ glitter
道具 指示器 インジケーター インジケータ indicator
道具 辅助线 ガイド guide
道具 重心 グルーブ groove
道具 脚底接地 足接地
道具 中心 センター center
道具 标识 ロゴ logo
道具 葱 ネギ negi
道具 武器 武器 weapon
道具 翅膀 羽 翼 wings wing
道具 尾巴 尻尾 しっぽ tail
其他 材质 材質 material mat
其他 线条 ライン line
其他 背面 裏 back
其他 后 後
其他 结 結び
其他 隐藏 hide hidden
其他 透明 透過 transparent
其他 白 白い white
其他 圣域 聖域
其他 黑 黒 black
其他 红 赤 red
其他 蓝 青 blue
其他 绿 緑 green
其他 黄色 黄 yellow
其他 粉 ピンク pink
其他 左 left
其他 右 right
"""
groups=[]
lex={}
for row in words.strip().splitlines():
    group,cn,*aliases=row.split()
    if group not in groups:groups.append(group)
    for token in [cn]+aliases:lex[token]=(group,cn)
def pat(s):
    return r'(?<![a-z])'+re.escape(s)+r'(?![a-z])' if s.isascii() else re.escape(s)
pattern=re.compile('|'.join(map(pat,sorted(lex,key=len,reverse=True))),re.I|re.ASCII)
prefix=re.compile(r'^【([^】]+)】')
def translate(s):
    s=unicodedata.normalize('NFKC',s.strip())
    s=re.sub(r'([a-z])([A-Z])',r'\1_\2',s)
    hits=[]
    def repl(m):
        g,c=lex[m[0].lower()]
        hits.append(g)
        return c
    s=pattern.sub(repl,s)
    s=re.sub(r'(头发|眼睛|皮肤|衣服|上衣|身体|裙子|手臂|衬衫|马尾|眼镜|鞋子)(?:[_ -]?\1)+',r'\1',s)
    g='道具' if '指示器' in s or '辅助线' in s else min(hits,key=groups.index,default='其他')
    return s,g
def infer(m):
    name=m.name.strip()
    if prefix.match(name):return prefix.match(name)[1],prefix.sub('',name) or '未命名','已有分组'
    cn,g=translate(name)
    if g!='其他':return g,cn,'名称'
    generic=re.fullmatch(r'[\d._\s-]*(?:材质)?[\d._\s-]*',cn)
    for s,why in [(m.en,'英文名'),(PureWindowsPath(m.tex).stem,'贴图推测')]:
        alt,group=translate(s)
        if group!='其他':
            return group,(alt+'_'+cn if generic and cn else alt if not cn else cn),why
    return '其他',cn or '未命名','待确认'

def names_for(rows,tag=True):
    used=set()
    out=[]
    for group,cn,_ in rows:
        base=('【'+group+'】' if tag else '')+cn
        n=base
        i=1
        while n.casefold() in used:
            i+=1
            n=base+'_'+str(i).zfill(2)
        out.append(n)
        used.add(n.casefold())
    return out


