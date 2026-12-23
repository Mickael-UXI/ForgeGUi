/* Light + sky presets. Colours only; intensity is tuned for ACES in engine.js.
 * from = key light direction, disc = moon/sun direction in the sky, lamps = default lamp power. */
const MOON=[1.25,1.4,1.7],d0=[.12,.3,-1];
export const MOODS={
 noite:{sky:'#5a72b8',gnd:'#2a1a20',amb:1.0,key:'#9fc0ff',keyI:1.0,from:[-.45,1,-.75],fog:'#1c2a50',fogD:.011,top:'#070d26',bot:'#2c4680',rim:'#6f9cf0',disc:d0,discS:.055,discC:MOON,wet:1,lamps:1},
 apagao:{sky:'#4a6aa8',gnd:'#12101a',amb:.36,key:'#8fb4ff',keyI:1.25,from:[-.6,.7,-1],fog:'#0e2036',fogD:.016,top:'#03060f',bot:'#0e2036',rim:'#5f8fe0',disc:d0,discS:.055,discC:MOON,wet:1,lamps:0},
 luta:{sky:'#5a78c0',gnd:'#201420',amb:.55,key:'#a8c8ff',keyI:1.75,from:[-.5,.8,-1],fog:'#152a4c',fogD:.013,top:'#060b1e',bot:'#28508a',rim:'#8fb8ff',disc:d0,discS:.055,discC:MOON,wet:1,lamps:0},
 toxico:{sky:'#4a6aa8',gnd:'#12101a',amb:.34,key:'#a8ffdc',keyI:1.5,from:[.15,.55,-1],fog:'#1a3a3c',fogD:.021,top:'#04080f',bot:'#23504e',rim:'#88ffd8',disc:d0,discS:.055,discC:[1.0,1.6,1.3],wet:1,lamps:0},
 arcano:{sky:'#7058b0',gnd:'#201420',amb:.52,key:'#c0a8ff',keyI:1.6,from:[.6,.8,-.8],fog:'#2a1c48',fogD:.013,top:'#0a0720',bot:'#4a2c78',rim:'#dc9cff',disc:d0,discS:.055,discC:[1.5,1.2,1.8],wet:1,lamps:0},
 fogo:{sky:'#a06848',gnd:'#201010',amb:.52,key:'#ffc49a',keyI:1.6,from:[-.6,.8,-.8],fog:'#40201a',fogD:.013,top:'#140710',bot:'#70361e',rim:'#ffbe7a',disc:d0,discS:.06,discC:[2.0,1.1,.6],wet:1,lamps:1},
 chefe:{sky:'#6a50a8',gnd:'#1c1020',amb:.5,key:'#c8a8ff',keyI:1.7,from:[.5,.8,-.9],fog:'#2a1840',fogD:.0085,top:'#0b0618',bot:'#5a2a78',rim:'#dc9cff',disc:d0,discS:.055,discC:[1.6,1.1,1.9],wet:1,lamps:0},
 tempestade:{sky:'#5f7f92',gnd:'#1a2228',amb:.7,key:'#bfe0f0',keyI:1.2,from:[-.4,.9,-.6],fog:'#33505f',fogD:.014,top:'#101b26',bot:'#4b6c7c',rim:'#a8e0ff',disc:d0,discS:.03,discC:[.8,.95,1.1],wet:1,lamps:1,cloud:'#3a5262',cloudK:.95},
 entardecer:{sky:'#ffc7a8',gnd:'#5a4a58',amb:1.25,key:'#ffc083',keyI:2.4,from:[-.8,.5,.35],fog:'#e0906c',fogD:.0056,top:'#4a3f8a',bot:'#ffa66a',rim:'#ffd0a0',disc:[-.35,.14,-1],discS:.075,discC:[2.6,1.7,.9],wet:.8,lamps:.8,day:1,cloud:'#ff9a86',cloudK:.7},
 dia:{sky:'#bfe2ff',gnd:'#7a8a55',amb:1.55,key:'#fff0cc',keyI:2.5,from:[-.55,.85,.5],fog:'#a9d8f5',fogD:.0058,top:'#2f86e0',bot:'#a9dcf8',rim:'#fff3d8',rimK:.45,disc:[-.6,.75,-.6],discS:.05,discC:[3,2.8,2.2],wet:.25,lamps:.35,day:1,cloud:'#ffffff',cloudK:.9},
 doce:{sky:'#ffd9f2',gnd:'#c78ad0',amb:1.5,key:'#fff0e0',keyI:2.2,from:[-.55,.85,.5],fog:'#ffc3e6',fogD:.0062,top:'#8a7dff',bot:'#ffc6ea',rim:'#ffffff',rimK:.45,disc:[-.6,.75,-.6],discS:.05,discC:[3,2.7,2.6],wet:.35,lamps:.6,day:1,cloud:'#fff4fb',cloudK:.9},
 magico:{sky:'#6fb0c8',gnd:'#24382c',amb:.85,key:'#b8f0ff',keyI:1.5,from:[-.5,.9,-.5],fog:'#1f4a52',fogD:.0125,top:'#0a1a33',bot:'#2f7a80',rim:'#8ffff0',disc:d0,discS:.075,discC:[1.2,1.7,1.6],wet:1,lamps:1}};
