local _, TF = ...
local t = TF.t
local categories = {"ASK","LAST","SAY","YELL","PARTY","RAID","GUILD","OFFICER","INSTANCE_CHAT"}
local panel, minimap, popup, category
local function label(parent, text, x, y, font)
    local s = parent:CreateFontString(nil,"ARTWORK",font or "GameFontHighlight")
    s:SetPoint("TOPLEFT",x,y)
    s:SetText(text)
    return s
end
local function button(parent, text, x, y, w, action)
    local b = CreateFrame("Button",nil,parent,"UIPanelButtonTemplate")
    b:SetPoint("TOPLEFT",x,y)
    b:SetSize(w,26)
    b:SetText(text)
    b:SetScript("OnClick",action)
    return b
end
function TF.choose()
    if not popup then
        popup = CreateFrame("Frame",nil,UIParent,"BackdropTemplate")
        popup:SetSize(330,338)
        popup:SetPoint("CENTER")
        popup:SetFrameStrata("DIALOG")
        popup:EnableMouse(true)
        popup:SetBackdrop({bgFile="Interface\\DialogFrame\\UI-DialogBox-Background",edgeFile="Interface\\DialogFrame\\UI-DialogBox-Border",edgeSize=24,insets={left=5,right=5,top=5,bottom=5}})
        label(popup,t("Choose a chat destination","Scegli una destinazione"),18,-20,"GameFontNormalLarge")
        for i=3,#categories do
            local kind=categories[i]
            button(popup,TF.labels[kind],18+((i-3)%2)*150,-50-math.floor((i-3)/2)*30,144,function()
                if not TF.available({kind=kind}) then
                    TF.notice("That destination is unavailable.", "Destinazione non disponibile.")
                    return
                end
                popup:Hide()
                TF.prepare({kind=kind})
            end)
        end
        local target=CreateFrame("EditBox",nil,popup,"InputBoxTemplate")
        target:SetPoint("TOPLEFT",23,-214)
        target:SetSize(280,25)
        target:SetAutoFocus(false)
        target:SetMaxLetters(80)
        target:SetScript("OnEscapePressed",function() popup:Hide() end)
        label(popup,t("Player name or joined channel name / number","Nome del giocatore o nome / numero del canale"),19,-188)
        local function addressed(kind)
            local value=strtrim(target:GetText())
            if kind=="CHANNEL" then
                local id,name=GetChannelName(tonumber(value) or value)
                value=id and id>0 and name or ""
            elseif value:find("[%s/|]") then value="" end
            if value=="" then
                TF.notice("Enter a player or a joined channel.", "Inserisci un giocatore o un canale attivo.")
                return
            end
            popup:Hide()
            TF.prepare({kind=kind,target=value})
        end
        button(popup,TF.labels.WHISPER,18,-248,144,function() addressed("WHISPER") end)
        button(popup,TF.labels.CHANNEL,168,-248,144,function() addressed("CHANNEL") end)
        button(popup,CLOSE,18,-291,120,function() popup:Hide() end)
        popup:SetScript("OnHide",function() target:ClearFocus(); target:SetText("") end)
    end
    popup:Show()
end
function TalkingForever_Settings()
    if category then Settings.OpenToCategory(category:GetID()) end
end

-- Match the outward offset used by other minimap buttons.
local mapButtonOffset=5
local corners={
    SQUARE="0000", ["CORNER-TOPLEFT"]="0001", ["CORNER-TOPRIGHT"]="0010",
    ["CORNER-BOTTOMLEFT"]="0100", ["CORNER-BOTTOMRIGHT"]="1000",
    ["SIDE-LEFT"]="0101", ["SIDE-RIGHT"]="1010", ["SIDE-TOP"]="0011",
    ["SIDE-BOTTOM"]="1100", ["TRICORNER-TOPLEFT"]="0111", ["TRICORNER-TOPRIGHT"]="1011",
    ["TRICORNER-BOTTOMLEFT"]="1101", ["TRICORNER-BOTTOMRIGHT"]="1110",
}
local function placeMapButton()
    local angle=math.rad(TF.db.mapAngle or 225)
    local dx,dy=math.cos(angle),math.sin(angle)
    local w=Minimap:GetWidth()/2+mapButtonOffset
    local h=Minimap:GetHeight()/2+mapButtonOffset
    local shape=corners[GetMinimapShape and GetMinimapShape() or "ROUND"]
    local corner=1+(dx<0 and 1 or 0)+(dy>0 and 2 or 0)
    local radius
    if shape and shape:sub(corner,corner)=="0" then
        radius=1/math.max(math.abs(dx)/w,math.abs(dy)/h)
    else
        radius=1/math.sqrt((dx/w)^2+(dy/h)^2)
    end
    minimap:ClearAllPoints()
    minimap:SetPoint("CENTER",Minimap,"CENTER",dx*radius,dy*radius)
end
local function dragMapButton()
    local cx,cy=Minimap:GetCenter()
    if not cx or not cy then return end
    local x,y=GetCursorPosition()
    local scale=Minimap:GetEffectiveScale()
    local dx,dy=x/scale-cx,y/scale-cy
    local distance=math.sqrt(dx*dx+dy*dy)
    if distance<1 then return end
    TF.db.mapAngle=math.deg(math.atan2(dy,dx))
    placeMapButton()
end
local function setup()
    TalkingForeverDB = type(TalkingForeverDB) == "table" and TalkingForeverDB or {}
    TF.db = TalkingForeverDB
    if TF.db.enabled == nil then TF.db.enabled = true end
    if type(TF.db.mapAngle) ~= "number" then TF.db.mapAngle=nil end
    TF.db.mapGap=nil
    if not tContains(categories, TF.db.destination) then TF.db.destination="ASK" end
    panel = CreateFrame("Frame")
    panel.name = "Talking Forever"
    label(panel,"Talking Forever",20,-20,"GameFontNormalHuge")
    local info=label(panel,t("Click the floating microphone to open chat and dictate. Review the message, then press Enter to send.",
        "Fai clic sul microfono mobile per aprire la chat e dettare. Controlla il messaggio e premi Invio per inviarlo."),20,-60)
    info:SetWidth(475)
    info:SetJustifyH("LEFT")
    local function check(key,en,it,y,changed)
        local c=CreateFrame("CheckButton",nil,panel,"UICheckButtonTemplate")
        c:SetPoint("TOPLEFT",18,y)
        c:SetChecked(TF.db[key])
        local s=label(panel,t(en,it),57,y-9)
        c:SetScript("OnClick",function(self)
            TF.db[key]=self:GetChecked() and true or false
            if changed then changed() end
        end)
    end
    check("enabled","Let Talking Forever open and fill WoW chat","Consenti a Talking Forever di aprire la chat e scriverci",-113)
    check("hideMap","Hide minimap button","Nascondi il pulsante minimappa",-149,function() minimap:SetShown(not TF.db.hideMap) end)
    label(panel,t("When the microphone opens chat","Quando il microfono apre la chat"),20,-204,"GameFontNormalLarge")
    local menu=CreateFrame("DropdownButton",nil,panel,"WowStyle1DropdownTemplate")
    menu:SetPoint("TOPLEFT",20,-232)
    menu:SetWidth(238)
    local help=label(panel,"",20,-270)
    help:SetWidth(470)
    help:SetJustifyH("LEFT")
    local function updateDestination()
        local choice=TF.db.destination
        if choice=="LAST" then
            help:SetText(t("Reopens the last channel or player you wrote to since login or /reload. If unavailable, you choose again.",
                "Riapre l’ultimo canale o giocatore a cui hai scritto dopo l’accesso o /reload. Se non è disponibile, scegli di nuovo."))
        elseif choice=="ASK" then
            help:SetText(t("Choose the channel or whisper recipient each time. An open chat keeps its recipient.",
                "Ogni volta scegli un canale o il destinatario di un sussurro. Una chat già aperta mantiene il destinatario."))
        else
            help:SetText(t("Used when chat is closed. If this channel is unavailable, you can choose another.",
                "Vale a chat chiusa. Se questo canale non è disponibile, puoi sceglierne un altro."))
        end
    end
    menu:SetDefaultText(TF.labels[TF.db.destination])
    menu:SetupMenu(function(_,root)
        for _,kind in ipairs(categories) do
            root:CreateRadio(TF.labels[kind],function(value) return TF.db.destination==value end,function(value)
                TF.db.destination=value
                updateDestination()
            end,kind)
        end
    end)
    updateDestination()
    label(panel,t("WoW shortcuts","Scorciatoie di WoW"),20,-344,"GameFontNormalLarge")
    local keys=label(panel,t("The optional Open chat for dictation binding opens the selected chat. You can assign it in WoW Keybindings. The floating microphone already opens chat.",
        "Il comando facoltativo «Apri la chat per dettare» apre la chat scelta. Puoi assegnarlo dai comandi di WoW. Il microfono mobile apre già la chat."),20,-373)
    keys:SetWidth(470)
    keys:SetJustifyH("LEFT")
    local result=label(panel,t("Find out what a key or mouse button does in WoW.","Scopri cosa fa in WoW un tasto o un pulsante del mouse."),20,-459)
    result:SetWidth(470)
    result:SetJustifyH("LEFT")
    local listen=CreateFrame("EditBox",nil,panel)
    listen:SetAutoFocus(false)
    listen:SetSize(1,1)
    listen:SetPoint("TOPLEFT",20,-452)
    listen:SetMaxLetters(1)
    listen:Hide()
    local probe
    local function finish(key)
        listen:ClearFocus()
        listen:Hide()
        probe:SetText(t("Test a shortcut","Prova una scorciatoia"))
        if not key then result:SetText(""); return end
        if IsShiftKeyDown() then key="SHIFT-"..key end
        if IsControlKeyDown() then key="CTRL-"..key end
        if IsAltKeyDown() then key="ALT-"..key end
        local action=GetBindingAction(key,true)
        local formatted=GetBindingText(key)
        result:SetText((formatted or key).."  —  "..(action and action~="" and
            (_G["BINDING_NAME_"..action] or action) or t("Available in WoW","Libero in WoW")))
    end
    probe=button(panel,t("Test a shortcut","Prova una scorciatoia"),20,-421,230,function()
        if listen:IsShown() then finish(); return end
        listen:Show()
        listen:SetFocus()
        probe:SetText(t("Press a key…","Premi un tasto…"))
        result:SetText(t("Try a key combination or a side mouse button here. Esc cancels.",
            "Premi una combinazione o un pulsante laterale sopra questo pulsante. Esc annulla."))
    end)
    listen:SetScript("OnKeyDown",function(_,key)
        if key=="ESCAPE" then finish()
        elseif not key:match("SHIFT$") and not key:match("CTRL$") and not key:match("ALT$") then finish(key) end
    end)
    probe:HookScript("OnMouseDown",function(_,key)
        if listen:IsShown() and (key=="Button4" or key=="Button5" or key=="MiddleButton" or key=="RightButton") then
            finish(({MiddleButton="BUTTON3",RightButton="BUTTON2"})[key] or key:upper())
        end
    end)
    if listen.EnableGamePadButton then
        listen:EnableGamePadButton(true)
        listen:SetScript("OnGamePadButtonDown",function(_,key) finish(key) end)
    end
    listen:SetScript("OnEditFocusLost",function(self)
        if self:IsShown() then self:Hide(); probe:SetText(t("Test a shortcut","Prova una scorciatoia")) end
    end)
    panel:HookScript("OnHide",function() if listen:IsShown() then finish() end end)
    category=Settings.RegisterCanvasLayoutCategory(panel,panel.name)
    Settings.RegisterAddOnCategory(category)
    TF.initVoiceDraft()
    minimap=CreateFrame("Button","TalkingForeverMapButton",Minimap)
    minimap:SetSize(31,31)
    minimap:SetFrameStrata("MEDIUM")
    minimap:SetFrameLevel(8)
    local rimSize=AddonCompartmentFrame and 50 or 53
    local back=minimap:CreateTexture(nil,"BACKGROUND")
    back:SetTexture(136467)
    back:SetSize(22,22)
    back:SetPoint("CENTER",minimap,"CENTER")
    local glyph=minimap:CreateTexture(nil,"ARTWORK")
    glyph:SetTexture("Interface\\AddOns\\TalkingForever\\MicrophoneGlyph")
    local glyphSize=rimSize*20/64
    glyph:SetSize(glyphSize,glyphSize)
    glyph:SetPoint("CENTER",back,"CENTER")
    local rim=minimap:CreateTexture(nil,"OVERLAY")
    rim:SetTexture(136430)
    rim:SetSize(rimSize,rimSize)
    -- The opening in the 64 px tracking texture is centered at (19.3,18.4).
    rim:SetPoint("TOPLEFT",minimap,"CENTER",-rimSize*19.3/64,rimSize*18.4/64)
    minimap:SetHighlightTexture(136477)
    placeMapButton()
    Minimap:HookScript("OnSizeChanged",placeMapButton)
    minimap:RegisterForClicks("LeftButtonUp","RightButtonUp")
    minimap:RegisterForDrag("LeftButton")
    local dragged=false
    minimap:SetScript("OnMouseDown",function() dragged=false end)
    minimap:SetScript("OnDragStart",function(self)
        dragged=true
        GameTooltip:Hide()
        self:SetScript("OnUpdate",dragMapButton)
    end)
    minimap:SetScript("OnDragStop",function(self)
        dragMapButton()
        self:SetScript("OnUpdate",nil)
    end)
    minimap:SetScript("OnHide",function(self) self:SetScript("OnUpdate",nil) end)
    minimap:SetScript("OnClick",function(_,which)
        if dragged then dragged=false; return end
        TalkingForever_Settings()
    end)
    minimap:SetScript("OnEnter",function(self)
        GameTooltip:SetOwner(self,"ANCHOR_LEFT")
        GameTooltip:AddLine("Talking Forever")
        GameTooltip:AddLine(t("Click to open settings.","Clic per aprire le impostazioni."))
        GameTooltip:AddLine(t("Drag around the minimap rim.","Trascina lungo il bordo della minimappa."))
        GameTooltip:Show()
    end)
    minimap:SetScript("OnLeave",function() GameTooltip:Hide() end)
    minimap:SetShown(not TF.db.hideMap)
    EventRegistry:RegisterCallback("ChatFrame.OnEditBoxPreSendText",function(_,box)
        if TF.db.enabled then TF.remember(box) end
    end,TF)
end
local events=CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:SetScript("OnEvent",function(_,event,name)
    if event=="ADDON_LOADED" and name=="TalkingForever" then setup()
    elseif event=="PLAYER_REGEN_DISABLED" and popup then popup:Hide() end
end)
SLASH_TALKINGFOREVER1="/tf"
SLASH_TALKINGFOREVER2="/talkingforever"
SlashCmdList.TALKINGFOREVER=function(cmd)
    if cmd=="chat" then TalkingForever_OpenDraft() else TalkingForever_Settings() end
end
