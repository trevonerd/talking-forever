local _,TF=...
local routes,index,caption
local function selectRoute(step)
    index=(index-1+step)%#routes+1
    local dest=routes[index]
    caption:SetText((dest.target or TF.labels[dest.kind]).."   ("..index.."/"..#routes..")")
end
function TF.highlightedPadDestination()
    if TF.padPicker and TF.padPicker:IsShown() then return routes[index] end
end
local function accept(save)
    local dest=routes[index]
    TF.padPicker:Hide()
    if TF.available(dest) then
        if save then TF.padDestination={kind=dest.kind,target=dest.target} end
        TF.prepare(dest)
    end
end

function TF.choosePadDestination()
    if InCombatLockdown() then return end
    routes={}
    local function add(dest)
        if TF.available(dest) then routes[#routes+1]=dest end
    end
    for _,kind in ipairs({"SAY","YELL","PARTY","RAID","GUILD","OFFICER","INSTANCE_CHAT"}) do
        add({kind=kind})
    end
    local channels={GetChannelList()}
    for i=1,#channels,3 do add({kind="CHANNEL",target=channels[i+1]}) end
    local last=TF.resolveDestination({kind="LAST"})
    if last and last.kind=="WHISPER" then add(last) end
    local player=UnitIsPlayer("target")
    if (not issecretvalue or not issecretvalue(player)) and player then
        local name,realm=UnitFullName("target")
        if (not issecretvalue or not (issecretvalue(name) or issecretvalue(realm))) and name then
            add({kind="WHISPER",target=(realm and realm~="") and name.."-"..realm or name})
        end
    end
    if not TF.padPicker then
        local frame=CreateFrame("Frame",nil,UIParent,"BackdropTemplate")
        frame:Hide()
        TF.padPicker=frame
        frame:SetSize(430,126)
        frame:SetPoint("CENTER")
        frame:SetFrameStrata("FULLSCREEN_DIALOG")
        frame:SetBackdrop({bgFile="Interface\\DialogFrame\\UI-DialogBox-Background",
            edgeFile="Interface\\DialogFrame\\UI-DialogBox-Border",edgeSize=20})
        local title=frame:CreateFontString(nil,"ARTWORK","GameFontNormalLarge")
        title:SetPoint("TOP",0,-18)
        title:SetText(TF.t("Choose a chat destination","Scegli una destinazione"))
        caption=frame:CreateFontString(nil,"ARTWORK","GameFontHighlightLarge")
        caption:SetPoint("CENTER")
        local hint=frame:CreateFontString(nil,"ARTWORK","GameFontHighlight")
        hint:SetPoint("BOTTOM",0,18)
        hint:SetText(TF.t("D-pad: select     A: use once     X: save     B: cancel","Frecce: scegli     A: usa     X: salva     B: annulla"))
        local function cancel()
            frame:Hide()
            if TF.micAction then TF.micAction(2) end
        end
        frame:EnableGamePadButton(true)
        frame:SetPropagateKeyboardInput(false)
        frame:SetScript("OnGamePadButtonDown",function(_,key)
            if key=="PADDRIGHT" or key=="PADDDOWN" then selectRoute(1)
            elseif key=="PADDLEFT" or key=="PADDUP" then selectRoute(-1)
            elseif key=="PAD1" then accept()
            elseif key=="PAD3" then accept(true)
            elseif key=="PAD2" then cancel() end
        end)
        frame:SetScript("OnKeyDown",function(_,key)
            if key=="ESCAPE" then cancel()
            elseif key=="LEFT" or key=="UP" then selectRoute(-1)
            elseif key=="RIGHT" or key=="DOWN" then selectRoute(1)
            elseif key=="ENTER" then accept() end
        end)
        frame:EnableKeyboard(true)
    end
    index=1
    selectRoute(0)
    TF.padPicker:Show()
end
