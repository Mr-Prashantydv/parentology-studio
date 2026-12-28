import React from 'react'
import {Composition,registerRoot} from 'remotion'
import {Reel,length,fps} from './Reel'
registerRoot(()=> <Composition component={Reel} id="Parentology" width={1080} height={1920} fps={fps} durationInFrames={30} calculateMetadata={({props})=>({durationInFrames:length(props.p)})}/>)
