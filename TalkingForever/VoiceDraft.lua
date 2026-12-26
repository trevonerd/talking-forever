-- The local draft receipt contains no recipient name or chat text.
local _, TF = ...
local current, lastKind, lastTarget, lastText, prepared, preparedText
local uninterrupted = false
local reset, openedRoute, padSend, lastSend, noteWimSend
local observed = setmetatable({}, {__mode="k"})
local function interrupt(box)
    if current == box then
        uninterrupted, prepared, preparedText = false,nil,nil
    end
end
local function observe(box, wim)
    if observed[box] then return end
    observed[box] = true
    local function closed(self)
        if current == self then reset() end
    end
    box:HookScript("OnHide",function(self)
        if padSend and padSend.box==self then padSend=nil end
        closed(self)
    end)
    if wim then
        box:HookScript("OnEnterPressed",function(self)
            if current~=self or not lastText or not lastText:find("%S") or InCombatLockdown() then return end
            local value=self:GetText()
            if (not issecretvalue or not issecretvalue(value)) and value=="" then noteWimSend(self) end
        end)
    end
    if hooksecurefunc and box.ClearChat then
        hooksecurefunc(box,"ClearChat",function(self)
            if padSend and padSend.box==self then padSend.cleared=true end
            closed(self)
        end)
    end
    box:HookScript("OnMouseDown", interrupt)
    box:HookScript("OnKeyUp",function(self,key)
        if key=="END" and current==self and self:HasFocus() and not InCombatLockdown()
            and not IsShiftKeyDown() and not IsControlKeyDown() and not IsAltKeyDown() then
            local text=self:GetText()
            if (not issecretvalue or not issecretvalue(text)) and self:GetCursorPosition()==#text then
                self:HighlightText(0,0)
                TF.prepareAppend(self)
            end
        end
    end)
    box:HookScript("OnKeyDown",function(self,key)
        if (IsControlKeyDown() and key=="A") or key=="LEFT" or key=="RIGHT" or
           key=="HOME" or key=="END" or key=="UP" or key=="DOWN" then interrupt(self) end
    end)
end
local serial = math.random(1, 16777214)
local destinations, nextDestination = {}, math.random(1, 16777214)
local destination, fingerprint
local revision = 0
noteWimSend=function(box)
    local route=TF.context(box)
    if not route or route.kind~=lastKind or route.target~=lastTarget then return end
    TF.remember(box)
    if GetTime then
        lastSend={box=box,id=serial,rev=revision,dest=destination,used=#lastText,hash=fingerprint,expires=GetTime()+2}
    end
end
reset = function()
    openedRoute=nil
    uninterrupted = false
    current, lastKind, lastTarget, lastText, prepared, preparedText = nil,nil,nil,nil,nil,nil
end
function TF.prepareAppend(box)
    prepared, preparedText = box, box:GetText()
end

function TF.draftStatus()
    local box = TF.activeChatBox() or current
    if not TF.db or not TF.db.enabled or not box or not box:IsVisible()
       or InCombatLockdown() then
        reset()
        return
    end
    local password,secure,ime=box:IsPassword(),box:IsSecureText(),box:IsInIMECompositionMode()
    if (issecretvalue and (issecretvalue(password) or issecretvalue(secure) or issecretvalue(ime))) or
       password or secure or ime then
        reset()
        return
    end
    local route = TF.context(box)
    if not route or not TF.available(route) then reset(); return end
    local text = box:GetText()
    if (issecretvalue and issecretvalue(text)) or text:match("^%s*/") then reset(); return end
    if current ~= box or lastKind ~= route.kind or lastTarget ~= route.target then
        if not box:HasFocus() then reset(); return end
        if current then prepared,preparedText=nil,nil end
        serial = serial % 16777215 + 1
        revision = 0
        current, lastKind, lastTarget = box, route.kind, route.target
        local key = route.kind .. ":" .. tostring(route.target or "")
        if not destinations[key] then
            nextDestination = nextDestination % 16777215 + 1
            destinations[key] = nextDestination
        end
        destination = destinations[key]
        uninterrupted = false
        observe(box,route.wim)
    end
    if text ~= lastText then
        revision = (revision + 1) % 256
        lastText = text
        fingerprint = 0
        for i=1,#text do fingerprint = (fingerprint*31 + text:byte(i)) % 65521 end
    end
    if preparedText ~= text then prepared, preparedText = nil,nil end
    if #text>255 then reset(); return end
    if not box:HasFocus() then
        return serial,revision,#text,0,8,destination,fingerprint,route
    end
    -- Ctrl+Space can leave a space in the focused chat. Its bytes still count
    -- toward the native limit and the companion's insertion confirmation.
    local blank = not text:find("%S")
    local atEnd = box:GetCursorPosition() == #text
    if blank or prepared == box then uninterrupted = true end
    if not atEnd then
        interrupt(box)
    end
    local bytes = #text
    local maxBytes, maxLetters = box:GetMaxBytes(), box:GetMaxLetters()
    local room = 255 - bytes
    if maxBytes > 0 then room = math.min(room, maxBytes-bytes) end
    if maxLetters > 0 then room = math.min(room, maxLetters-box:GetNumLetters()) end
    local flags = (blank or prepared == box) and 1 or 0
    if not blank and uninterrupted then flags = flags + 4 end
    if text ~= "" and not text:match("%s$") then flags = flags + 2 end
    if serial==openedRoute then flags=flags+16 end
    return serial,revision,bytes,math.max(0,room),flags,destination,fingerprint,route
end

-- ClearChat resets the normal draft identity, even when controller chat keeps focus.
function TF.noteChatSend(box)
    padSend=nil
    lastSend=nil
    if current~=box or not box.chatFrame then return end
    local id,rev,used,_,flags,dest,hash=TF.draftStatus()
    if id and current==box and used>0 and flags~=8 then
        lastSend={box=box,id=id,rev=rev,dest=dest,used=used,hash=hash,expires=GetTime()+2}
        if TF.padMode() then padSend=lastSend end
    end
end

function TF.markOpened()
    openedRoute=TF.draftStatus()
end

function TF.focusPausedDraft()
    if TF.padMode() or not current or not GetCurrentKeyBoardFocus or GetCurrentKeyBoardFocus() then return end
    local _,_,_,_,flags,_,_,route=TF.draftStatus()
    if flags==8 then
        if route.wim then current:SetFocus() else ChatFrameUtil.ActivateChat(current) end
    end
end

-- Small position marker for cold starts and drags. Only geometry is encoded here.
-- Parenting to the badge also hides the marker during loading and UI hides.
local function createLocator(badge)
    local frame=CreateFrame("Frame",nil,badge)
    frame:Hide()
    local tiles={}
    local lastX,lastY,scale
    return function(px)
        local left,top=badge:GetLeft(),badge:GetTop()
        if not left or not top or px<=0 then frame:Hide(); return end
        local parentLeft,parentTop=UIParent:GetLeft(),UIParent:GetTop()
        if not parentLeft or not parentTop then frame:Hide(); return end
        local x=math.floor((left-parentLeft)/px+.5)
        local y=math.floor((parentTop-top)/px+.5)
        if x<0 or y<0 or x>65535 or y>65535 then frame:Hide(); return end
        if scale~=px then
            scale=px
            frame:ClearAllPoints()
            frame:SetPoint("TOPLEFT",UIParent,"TOPLEFT",12*px,-12*px)
            frame:SetSize(24*px,6*px)
            for i=1,16 do
                local tile=tiles[i] or frame:CreateTexture(nil,"OVERLAY")
                tiles[i]=tile
                tile:ClearAllPoints()
                tile:SetPoint("TOPLEFT",frame,"TOPLEFT",math.floor((i-1)/2)*3*px,-((i-1)%2)*3*px)
                tile:SetSize(3*px,3*px)
            end
        end
        if x~=lastX or y~=lastY then
            lastX,lastY=x,y
            local data={219,93,math.floor(x/256),x%256,math.floor(y/256),y%256,0,0}
            for i=1,6 do
                data[7]=(data[7]+i*data[i])%251
                data[8]=(data[8]+data[i])%251
            end
            for i,tile in ipairs(tiles) do
                local byte=data[math.ceil(i/2)]
                local v=i%2==1 and math.floor(byte/16) or byte%16
                tile:SetColorTexture(16*(1+math.floor(v/4))/255,16*(1+v%4)/255,24/255,1)
            end
        end
        frame:Show()
    end
end

function TF.initVoiceDraft(mic, showDestination, onCompanionReady, mapButton)
    local badge=CreateFrame("Frame",nil,UIParent)
    local badgeLevel=badge:GetFrameLevel()
    badge:Hide()
    -- Two bevels around the original microphone. Each metal finish has its own highlights.
    local tiles,layout,valuesByTile,enabledTiles={},{},{},{}
    local function edge(x,y,light)
        layout[#layout+1]={x,y,light}
        tiles[#layout]=badge:CreateTexture(nil,"OVERLAY")
    end
    for x=1,12 do
        if x>6 then edge(x,0,true) end
        edge(x,13,false)
    end
    for y=1,12 do edge(0,y,true); edge(13,y,false) end
    for x=2,11 do edge(x,1,false); edge(x,12,true) end
    for y=2,10 do edge(1,y,false); edge(12,y,true) end
    local function paint(i)
        local light=layout[i][3]
        local r,g,b=light and 151 or 81,light and 122 or 60,light and 76 or 32
        local v=enabledTiles[i] and valuesByTile[i]
        if v then
            r,b=r+8*math.floor(v/4),b+8*(v%4)
        else
            r,g,b=r+12,g+10,b+12
        end
        tiles[i]:SetColorTexture(r/255,g/255,b/255,1)
    end
    for i=1,#tiles do paint(i) end
    local function showTile(i,on)
        enabledTiles[i]=on
        paint(i)
    end
    local glyph=badge:CreateTexture(nil,"ARTWORK")
    glyph:SetTexture("Interface\\AddOns\\TalkingForever\\MicrophoneGlyph")
    glyph:SetPoint("CENTER",badge,"CENTER",0,0)
    local notches={}
    -- The ends of both colour ranges double as highlights on the upper lip.
    local finishes={{81,60,32},{105,60,56},{151,122,76},{175,122,100},{151,122,76},{105,60,56}}
    for i,colour in ipairs(finishes) do
        local notch=badge:CreateTexture(nil,"OVERLAY")
        notch:SetColorTexture(colour[1]/255,colour[2]/255,colour[3]/255,1)
        notches[i]=notch
    end
    local updateLocator=createLocator(badge)
    local bindingOwner=CreateFrame("Frame",nil,UIParent)
    local bridgeKey, bridgeAction, repeatKey
    local function bindingValid(key,action)
        if not key then return false end
        local chord="CTRL-SHIFT-F"..key
        return GetBindingAction(chord,true)==action and GetBindingAction(chord,false)==""
    end
    local function reserve(action,highest)
        for n=highest,highest-5,-1 do
            local chord="CTRL-SHIFT-F"..n
            if GetBindingAction(chord,true)=="" then
                SetOverrideBinding(bindingOwner,false,chord,action)
                if bindingValid(n,action) then return n end
            end
        end
    end
    local function checkBindings()
        if InCombatLockdown() or not SetOverrideBinding then return end
        local action=TF.companionReady and "TALKINGFOREVER_DRAFT" or "TALKINGFOREVER_COMPANION"
        if bridgeAction==action and bindingValid(bridgeKey,action) then
            if not TF.companionReady or bindingValid(repeatKey,"TALKINGFOREVER_REPEAT") then return end
        end
        ClearOverrideBindings(bindingOwner)
        bridgeAction=action
        -- A delayed confirmation keystroke must never open chat after setup.
        bridgeKey=reserve(action,TF.companionReady and 12 or 6)
        repeatKey=TF.companionReady and bridgeKey and reserve("TALKINGFOREVER_REPEAT",12)
    end
    local nativeKey, pendingBox, pendingDest, expires
    function TF.queuePadChat(box,dest)
        if InCombatLockdown() or GetCurrentKeyBoardFocus() then return end
        if not bindingValid(nativeKey,"OPENCHAT") then nativeKey=reserve("OPENCHAT",12) end
        if nativeKey then
            pendingBox,pendingDest,expires=box,dest,GetTime()+3
        else
            TF.notice("No free shortcut for native chat.","Nessuna scorciatoia libera per la chat nativa.")
        end
    end
    function TF.cancelPadChat() pendingBox,pendingDest=nil,nil end
    local function canUseBinding(activeChat)
        return not InCombatLockdown() and not activeChat and GetCurrentKeyBoardFocus
            and not GetCurrentKeyBoardFocus() and bindingValid(bridgeKey,bridgeAction)
    end
    local loading
    function TalkingForever_ConfirmCompanion()
        if loading or TF.companionReady or not canUseBinding(TF.activeChatBox()) then return end
        TF.companionReady=true
        C_Timer.After(0,checkBindings)
        onCompanionReady()
    end
    bindingOwner:RegisterEvent("PLAYER_ENTERING_WORLD")
    bindingOwner:RegisterEvent("PLAYER_REGEN_ENABLED")
    bindingOwner:RegisterEvent("UPDATE_BINDINGS")
    bindingOwner:RegisterEvent("LOADING_SCREEN_ENABLED")
    bindingOwner:RegisterEvent("LOADING_SCREEN_DISABLED")
    bindingOwner:SetScript("OnEvent",function(_,event)
        if event=="LOADING_SCREEN_ENABLED" then
            loading=true
            TF.companionProbeSince=nil
            badge:Hide()
        else
            if event=="LOADING_SCREEN_DISABLED" then loading=false end
            C_Timer.After(0,checkBindings)
        end
    end)
    local previous, scale, anchor, lastRows, commandsVisible, micBounds, gamepadVisible, previousGamepad
    local epoch=math.random(1,16777215)
    local commands={204,91,math.floor(epoch/65536),math.floor(epoch/256)%256,epoch%256,0,0,0,0}
    local function drawRows(values,offset)
        for row,v in ipairs(values) do
            for half=0,1 do
                local nibble=half==0 and math.floor(v/16) or v%16
                local i=(offset+row-1)*2+half+1
                valuesByTile[i]=nibble
                if enabledTiles[i] then paint(i) end
            end
        end
    end
    local function drawCommands()
        local checksum=0
        for i=1,8 do checksum=(checksum+i*commands[i])%251 end
        commands[9]=checksum
        drawRows(commands,18)
    end
    drawCommands()
    function TF.micAction(action)
        -- Keep the last four clicks in order across frames skipped by the companion.
        commands[6]=(commands[6]+1)%256
        commands[7]=(commands[7]*4+action)%256
        drawCommands()
    end
    local gamepadSequence, gamepadActions=0,0
    local function drawGamepad()
        local pad={216,gamepadSequence,gamepadActions%256,math.floor(gamepadActions/256),math.floor(GetTime()*4)%256,0}
        for i=1,5 do pad[6]=(pad[6]+i*pad[i])%251 end
        local encoded=string.char(unpack(pad))
        if encoded~=previousGamepad then
            drawRows(pad,34)
            previousGamepad=encoded
        end
    end
    function TF.gamepadAction(action)
        gamepadSequence=(gamepadSequence+1)%256
        gamepadActions=(gamepadActions*8+action)%4096
        if gamepadVisible then drawGamepad() end
    end
    local function update()
        local nativeOpen
        if pendingBox then
            if not TF.padMode() or not TF.db.enabled or InCombatLockdown() or GetTime()>expires
                or not bindingValid(nativeKey,"OPENCHAT") then
                TF.cancelPadChat()
            elseif pendingBox:HasFocus() then
                local box,dest=pendingBox,pendingDest
                TF.cancelPadChat()
                TF.finishPadChat(box,dest)
            elseif GetCurrentKeyBoardFocus() then
                TF.cancelPadChat()
            else
                nativeOpen=nativeKey
            end
        end
        local id,rev,used,room,flags,dest,signature,route
        if TF.companionReady then id,rev,used,room,flags,dest,signature,route=TF.draftStatus() end
        local activeChat=TF.activeChatBox()
        -- Controller mode can leave the native edit box visible and unfocused after sending.
        local emptyPadChat=flags==8 and used==0 and route and not route.wim
            and InputUtil and InputUtil.IsGamepadUIEnabled and InputUtil.IsGamepadUIEnabled()
            and (not activeChat or activeChat==current)
        local idleBinding=(not id or emptyPadChat) and canUseBinding(activeChat and not emptyPadChat)
        local canConfirm=not TF.companionReady and idleBinding
        local canOpen=TF.companionReady and bridgeAction=="TALKINGFOREVER_DRAFT" and TF.db.enabled and idleBinding
        local showMic=TF.companionReady and mic and mic:IsVisible()
        local showGamepad=TF.gamepadStatus and TF.gamepadStatus(activeChat,id and flags~=8)
        local pickerOpen=TF.choosingDestination and TF.choosingDestination()
        if showMic and showDestination then
            local selected=pendingDest or (TF.highlightedPadDestination and TF.highlightedPadDestination())
            if emptyPadChat or (padSend and padSend.cleared and used==0 and TF.padMode()) then
                showDestination(nil,false,false,selected)
            else
                showDestination(route,activeChat,flags==8,selected)
            end
        end
        if not id and not canOpen and not canConfirm and not showMic and not showGamepad and not pickerOpen then
            badge:Hide()
            TF.companionProbeSince=nil
            if mapButton then mapButton.glyph:Show() end
            return
        end
        local width=GetPhysicalScreenSize()
        if not width or width <= 0 then
            badge:Hide()
            TF.companionProbeSince=nil
            return
        end
        local px=UIParent:GetWidth()/width
        local host=showMic and mic or (mapButton and mapButton:IsVisible() and mapButton) or Minimap or UIParent
        if mapButton then mapButton.glyph:SetShown(host~=mapButton) end
        if px~=scale or anchor~=host then
            scale,anchor=px,host
            -- The grille and its signal pixels must be covered along with the floating button.
            badge:SetFrameStrata(showMic and mic:GetFrameStrata() or "TOOLTIP")
            badge:SetFrameLevel(showMic and mic:GetFrameLevel()+1 or badgeLevel)
            glyph:SetShown(host==mic or host==mapButton)
            badge:ClearAllPoints()
            if host==UIParent then
                badge:SetPoint("TOPRIGHT",host,"TOPRIGHT",-12*px,-12*px)
            elseif host==mic then
                badge:SetPoint("CENTER",host,"CENTER",-1.5,.5)
            elseif host==mapButton then
                badge:SetPoint("CENTER",host,"CENTER")
            else
                badge:SetPoint("BOTTOM",host,"BOTTOM",0,3*px)
            end
            badge:SetSize(42*px,42*px)
            glyph:SetSize(28*px,28*px)
            for i,notch in ipairs(notches) do
                notch:ClearAllPoints()
                notch:SetPoint("TOPLEFT",badge,"TOPLEFT",3*i*px,0)
                notch:SetSize(3*px,3*px)
            end
            for i,point in ipairs(layout) do
                tiles[i]:ClearAllPoints()
                tiles[i]:SetPoint("TOPLEFT",badge,"TOPLEFT",3*point[1]*px,-3*point[2]*px)
                tiles[i]:SetSize(3*px,3*px)
            end
        end
        local showCommands=(showMic or showGamepad or pickerOpen) and true or false
        if showCommands~=commandsVisible then
            for i=37,54 do showTile(i,showCommands) end
            commandsVisible=showCommands
        end
        if showGamepad~=gamepadVisible then
            for i=69,80 do showTile(i,showGamepad and true or false) end
            gamepadVisible=showGamepad
        end
        if showGamepad then drawGamepad() end
        local bounds={0,0,0,0,0,0,0}
        if showMic then
            local left,top=mic:GetLeft(),mic:GetTop()
            local parentLeft,parentTop=UIParent:GetLeft(),UIParent:GetTop()
            if left and top and parentLeft and parentTop and px>0 then
                local x=math.floor((left-parentLeft)/px+.5)
                local y=math.floor((parentTop-top)/px+.5)
                local size=math.floor(mic:GetWidth()/px+.5)
                if x>=0 and x<65536 and y>=0 and y<65536 and size>0 and size<256 then
                    bounds={215,math.floor(x/256),x%256,math.floor(y/256),y%256,size,0}
                    for i=1,6 do bounds[7]=(bounds[7]+i*bounds[i])%251 end
                end
            end
        end
        local geometry=string.char(unpack(bounds))
        if geometry~=micBounds then
            micBounds=geometry
            for i=55,68 do showTile(i,bounds[1]~=0) end
            drawRows(bounds,27)
        end
        local choosing=pickerOpen and 1 or 0
        if commands[8]~=choosing then
            commands[8]=choosing
            drawCommands()
        end
        local values={}
        if padSend and (GetTime()>padSend.expires or not TF.padMode() or not id
            or padSend.box~=activeChat or flags==8 or used~=0 and padSend.cleared) then padSend=nil end
        if padSend and padSend.cleared and used==0 and flags%2==1 then
            local sent=padSend
            values={218,math.floor(sent.id/65536),math.floor(sent.id/256)%256,sent.id%256,sent.rev,
                math.floor(sent.dest/65536),math.floor(sent.dest/256)%256,sent.dest%256,0}
            for i=1,8 do values[9]=(values[9]+i*values[i])%251 end
            values[10],values[11],values[12]=sent.used,math.floor(sent.hash/256),sent.hash%256
            values[13]=(values[9]+10*values[10]+11*values[11]+12*values[12])%251
        elseif nativeOpen then
            values={217,61,nativeOpen,255-nativeOpen,149}
        elseif canConfirm then
            values={214,59,bridgeKey,255-bridgeKey,148}
        elseif canOpen then
            values={213,58,bridgeKey,255-bridgeKey,147}
            if bindingValid(repeatKey,"TALKINGFOREVER_REPEAT") then
                values[6],values[7]=repeatKey,255-repeatKey
            end
            if lastSend and GetTime()<=lastSend.expires then
                local sent=lastSend
                values[6],values[7]=values[6] or 0,values[7] or 0
                values[8],values[9],values[10]=math.floor(sent.id/65536),math.floor(sent.id/256)%256,sent.id%256
                values[11],values[12],values[13]=math.floor(sent.dest/65536),math.floor(sent.dest/256)%256,sent.dest%256
                values[14],values[15],values[16]=sent.used,math.floor(sent.hash/256),sent.hash%256
                values[17]=0
                for i=1,16 do values[17]=(values[17]+i*values[i])%251 end
            end
        elseif id then
            values={165,math.floor(id/65536),math.floor(id/256)%256,id%256,rev,used,room,flags,0,90}
            for i=1,8 do values[9]=(values[9]+i*values[i])%251 end
            values[11],values[12],values[13]=math.floor(dest/65536),math.floor(dest/256)%256,dest%256
            values[14],values[15],values[16]=math.floor(signature/256),signature%256,0
            for i=1,15 do values[16]=(values[16]+i*values[i])%251 end
            values[17]=math.floor(GetTime()*4)%256
            values[18]=(values[16]+values[17])%251
        end
        local state=string.char(unpack(values))
        if previous~=state then
            previous=state
            if lastRows~=#values then
                for i=1,36 do showTile(i,i<=#values*2) end
                lastRows=#values
            end
            drawRows(values,0)
        end
        badge:Show()
        updateLocator(px)
        if canConfirm and badge:IsVisible() and not IsModifierKeyDown() and not IsMouseButtonDown() then
            TF.companionProbeSince=TF.companionProbeSince or GetTime()
        else
            TF.companionProbeSince=nil
        end
    end
    local watcher=CreateFrame("Frame",nil,UIParent)
    local elapsed=1
    watcher:SetScript("OnUpdate",function(_,dt)
        if loading then return end
        elapsed=elapsed+(dt or 0)
        if current or TF.activeChatBox() or elapsed>=.12 then
            elapsed=0
            update()
        end
    end)
end
