local _, TF = ...
local italian = GetLocale() == "itIT"
function TF.t(en, it) return italian and it or en end
BINDING_HEADER_TALKINGFOREVER = "Talking Forever"
BINDING_NAME_TALKINGFOREVER_DRAFT = TF.t("Open chat for dictation", "Apri la chat per dettare")
BINDING_NAME_TALKINGFOREVER_SETTINGS = TF.t("Open settings", "Apri impostazioni")
TF.labels = {
    ASK=TF.t("Choose each time","Scegli ogni volta"), LAST=TF.t("Last chat used","Ultima chat usata"),
    SAY=SAY or "Say", YELL=YELL or "Yell", PARTY=PARTY or "Party", RAID=RAID or "Raid",
    GUILD=GUILD or "Guild", OFFICER=OFFICER or "Officer", INSTANCE_CHAT=INSTANCE or "Instance",
    WHISPER=WHISPER or "Whisper", BN_WHISPER="Battle.net", CHANNEL=CHANNEL or "Channel",
}
function TF.notice(en,it)
    DEFAULT_CHAT_FRAME:AddMessage("|cffffcc66Talking Forever|r  " .. TF.t(en,it or en))
end

function TF.padMode()
    return InputUtil and InputUtil.IsGamepadUIEnabled and InputUtil.IsGamepadUIEnabled()
end
