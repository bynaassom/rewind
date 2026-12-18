// RGBA8, 720p. Same 32x32 blocks, two-pixel search step and
// luminance weights as FastMotionRenderer. Half steps land on whole pixels.
@group(0) @binding(0) var<storage,read> a: array<u32>;
@group(0) @binding(1) var<storage,read> b: array<u32>;
@group(0) @binding(2) var<storage,read_write> outFrame: array<u32>;
var<workgroup> scores: array<f32,81>;
var<workgroup> halfMotion: vec2i;

fn idx(p:vec2i) -> u32 {
    let xy=clamp(p,vec2i(0),vec2i(1279,719));
    return u32(xy.y*1280+xy.x);
}
fn offset(i:u32) -> vec2i {
    return vec2i(i32(i%9u)-4,i32(i/9u)-4);
}
@compute @workgroup_size(128)
fn warp(@builtin(workgroup_id) block:vec3u,@builtin(local_invocation_index) k:u32) {
    let origin=vec2i(block.xy)*32;
    if k<81u {
        let d=offset(k)*2;
        var cost=0.0;
        for(var y=4;y<=28;y+=4) {
            for(var x=4;x<=28;x+=4) {
                let p=origin+vec2i(x,y);
                let diff=unpack4x8unorm(a[idx(p)])-unpack4x8unorm(b[idx(p+d)]);
                let error=dot(diff.rgb,vec3f(0.2126,0.7152,0.0722));
                cost+=error*error;
            }
        }
        scores[k]=cost+0.000001*dot(vec2f(d),vec2f(d));
    }
    workgroupBarrier();
    if k==0u {
        var best=40u;
        for(var i=0u;i<81u;i++) {
            if scores[i]<scores[best] { best=i; }
        }
        halfMotion=offset(best);
    }
    workgroupBarrier();
    for(var i=k;i<1024u;i+=128u) {
        let p=origin+vec2i(i32(i%32u),i32(i/32u));
        if p.y<720 {
            let left=unpack4x8unorm(a[idx(p-halfMotion)]);
            let right=unpack4x8unorm(b[idx(p+halfMotion)]);
            outFrame[idx(p)]=pack4x8unorm((left+right)*0.5);
        }
    }
}
