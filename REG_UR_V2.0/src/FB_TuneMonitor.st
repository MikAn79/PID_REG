FUNCTION_BLOCK FB_TuneMonitor
VAR_INPUT
    FeedFlow : REAL;
    UseFeedFlow : BOOL;
    FeedFlowValid : BOOL;
    FeedPressIn : REAL;
    UseFeedPressIn : BOOL;
    FeedPressInValid : BOOL;
    FeedPressOut : REAL;
    UseFeedPressOut : BOOL;
    FeedPressOutValid : BOOL;
    SteamFlow : REAL;
    UseSteamFlow : BOOL;
    SteamFlowValid : BOOL;
    SteamPress : REAL;
    UseSteamPress : BOOL;
    SteamPressValid : BOOL;
    StemPos : REAL;
    UseStemPos : BOOL;
    StemPosValid : BOOL;
END_VAR
VAR_OUTPUT
    ChannelMask : INT;
    PressureDrop : REAL;
END_VAR

(* Входы доступны в Watch. Биты маски соответствуют порядку каналов. *)
ChannelMask := 0;
IF UseFeedFlow AND FeedFlowValid THEN
    ChannelMask := ChannelMask + 1;
END_IF;
IF UseFeedPressIn AND FeedPressInValid THEN
    ChannelMask := ChannelMask + 2;
END_IF;
IF UseFeedPressOut AND FeedPressOutValid THEN
    ChannelMask := ChannelMask + 4;
END_IF;
IF UseSteamFlow AND SteamFlowValid THEN
    ChannelMask := ChannelMask + 8;
END_IF;
IF UseSteamPress AND SteamPressValid THEN
    ChannelMask := ChannelMask + 16;
END_IF;
IF UseStemPos AND StemPosValid THEN
    ChannelMask := ChannelMask + 32;
END_IF;
PressureDrop := 0.0;
IF UseFeedPressIn AND FeedPressInValid AND UseFeedPressOut AND FeedPressOutValid THEN
    PressureDrop := FeedPressIn - FeedPressOut;
END_IF;

END_FUNCTION_BLOCK
