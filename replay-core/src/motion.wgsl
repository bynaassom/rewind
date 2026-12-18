// Packed RGBA8 or BGRA8. Same 32x32 blocks, two-pixel search step and
// luminance weights as FastMotionRenderer. Half steps land on whole pixels.
@group(0) @binding(0) var<storage,read> a: array<u32>;
@group(0) @binding(1) var<storage,read> b: array<u32>;
@group(0) @binding(2) var<storage,read_write> outFrame: array<u32>;
// width, height, temporal fraction, BGRA flag
@group(0) @binding(3) var<uniform> params: vec4f;
var<workgroup> scores: array<f32,81>;
var<workgroup> halfMotion: vec2i;

fn idx(p:vec2i) -> u32 {
    let xy=clamp(p,vec2i(0),vec2i(params.xy)-vec2i(1));
    return u32(xy.y*i32(params.x)+xy.x);
}
fn bilinear(first:bool, pos:vec2f) -> vec4f {
    let base=vec2i(floor(pos));
    let f=fract(pos);
    let i=idx(base);
    let j=idx(base+vec2i(1,0));
    let k=idx(base+vec2i(0,1));
    let l=idx(base+vec2i(1,1));
    var px:vec4u;
    if first { px=vec4u(a[i],a[j],a[k],a[l]); }
    else { px=vec4u(b[i],b[j],b[k],b[l]); }
    return mix(mix(unpack4x8unorm(px.x),unpack4x8unorm(px.y),f.x),
               mix(unpack4x8unorm(px.z),unpack4x8unorm(px.w),f.x),f.y);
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
                let error=dot(select(diff.rgb,diff.bgr,params.w>0.0),vec3f(0.2126,0.7152,0.0722));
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
        if all(p<vec2i(params.xy)) {
            let t=params.z;
            if t==0.5 {
                let left=unpack4x8unorm(a[idx(p-halfMotion)]);
                let right=unpack4x8unorm(b[idx(p+halfMotion)]);
                outFrame[idx(p)]=pack4x8unorm((left+right)*0.5);
            } else {
                let v=vec2f(halfMotion)*2.0;
                let left=bilinear(true,vec2f(p)-v*t);
                let right=bilinear(false,vec2f(p)+v*(1.0-t));
                outFrame[idx(p)]=pack4x8unorm(mix(left,right,t));
            }
        }
    }
}
