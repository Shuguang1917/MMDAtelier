// Local Material You / Monet palette generation. This module has no DOM dependencies.
import {Hct} from './vendor/monet/hct/hct.js';
import {hexFromArgb,argbFromHex} from './vendor/monet/utils/string_utils.js';
import {Score} from './vendor/monet/score/score.js';
import {QuantizerCelebi} from './vendor/monet/quantize/quantizer_celebi.js';
import {SchemeTonalSpot} from './vendor/monet/scheme/scheme_tonal_spot.js';
import {SchemeVibrant} from './vendor/monet/scheme/scheme_vibrant.js';
import {SchemeExpressive} from './vendor/monet/scheme/scheme_expressive.js';
import {SchemeNeutral} from './vendor/monet/scheme/scheme_neutral.js';
import {SchemeMonochrome} from './vendor/monet/scheme/scheme_monochrome.js';

const variants={tonal:SchemeTonalSpot,vivid:SchemeVibrant,expressive:SchemeExpressive,neutral:SchemeNeutral,mono:SchemeMonochrome};
const hex=x=>hexFromArgb(x).toUpperCase();
export function extract(samples){
    if(!samples?.length)return [];
    const pixels=Uint32Array.from(samples.slice(0,6400),n=>0xff000000|(n&0xffffff));
    // Wsmeans uses randomized initial cluster indices. Make the result repeatable
    // for a given sample. This synchronous block runs in the dedicated worker.
    const rand=Math.random;
    let state=0x71c04513,counts;
    try{
        Math.random=()=>((state=(Math.imul(1664525,state)+1013904223)>>>0)/4294967296);
        counts=QuantizerCelebi.quantize(pixels,Math.min(40,pixels.length));
    }finally{Math.random=rand}
    const top=[...counts.entries()].sort((a,b)=>b[1]-a[1])[0]?.[0]??pixels[0];
    const candidates=Score.score(counts,{desired:5,fallbackColorARGB:top});
    return [...new Set(candidates.map(hex))];
}
export function colors({seed,dark=false,style='tonal',contrast=false}){
    const C=Object.hasOwn(variants,style)?variants[style]:SchemeTonalSpot;
    const s=new C(Hct.fromInt(argbFromHex(seed)),dark,contrast?.5:0);
    const p=s.primaryPalette,n=s.neutralPalette,v=s.neutralVariantPalette,t=s.tertiaryPalette;
    const tone=(pal,light,d)=>hex(pal.tone(dark?d:light));
    // Use the Material dynamic color roles for controls. Supplement them with
    // intermediate HCT tones for the dense editor and its layered surfaces.
    return {
        bg:tone(n,96,7),panel:tone(n,100,12),sub:tone(n,97,16),raised:tone(n,94,20),active:tone(v,91,24),
        ink:hex(s.onSurface),text:tone(v,contrast?18:28,contrast?92:84),
        muted:tone(v,contrast?25:39,contrast?88:73),line:tone(v,contrast?70:89,contrast?43:24),
        border:tone(v,contrast?49:79,contrast?64:34),
        primary:hex(s.primary),deep:tone(p,contrast?12:28,contrast?97:91),on:hex(s.onPrimary),
        tint:tone(p,90,30),soft:tone(p,96,21),accent2:tone(t,40,80),accent3:hex(s.secondary),
        altTint:tone(t,90,29),altInk:tone(t,26,91),stageSky:tone(p,88,23),stageHaze:tone(n,99,15),stageMist:tone(t,90,17),
        trackLine:tone(v,71,43),skeleton:tone(p,37,85),skeletonSide:tone(t,32,89),
        sw1:tone(p,68,63),sw2:tone(p,81,49),sw3:tone(t,76,63)
    };
}

