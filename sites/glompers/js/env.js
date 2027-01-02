// where the game runs. The website uses small binary files and real online play.
export const ENV={bin:true,online:true,ws:(location.protocol==='https:'?'wss://':'ws://')+location.host+'/srv/ws'};
